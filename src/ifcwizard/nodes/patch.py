# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Whole-model operations with IfcPatch: move, rotate, merge, extract, convert.

IfcPatch (``ifcpatch``, LGPL-3.0, part of the IfcOpenShell project) is a
collection of "recipes" that change a whole model at once. This module has

* friendly nodes for the recipes people need most (category "IFC / Model"),
  with lengths in metres like every other IFC Wizard node, and
* :func:`register_patch_recipes`, which makes one advanced node per recipe
  (category "IfcOpenShell patch / ..."), like ``nodes/generated.py`` does for
  ``ifcopenshell.api`` and ``ifcopenshell.util``.

Recipes change the model in place (or return a new one), so every node here
has side effects: the engine then always starts from a freshly loaded model.

Changing the schema ("Change IFC Schema") is a conversion the user asks for
explicitly. IFC Wizard never does it on its own.
"""

from __future__ import annotations

import contextlib
import importlib
import inspect
import io
import logging
import pkgutil
from collections.abc import Iterator
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.unit

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import NodeRegistry, register_node
from ifcwizard.core.types import Access, PortType, literal_options, port_type_from_hint
from ifcwizard.introspect import _annotation_to_text

logger = logging.getLogger(__name__)

DOCS = "https://docs.ifcopenshell.org/autoapi/ifcpatch/recipes"
CATEGORY = "IFC / Model"
LENGTH_UNITS = ("METER", "CENTIMETER", "MILLIMETER", "DECIMETER", "KILOMETER", "FOOT", "INCH")


def run_recipe(file: ifcopenshell.file, recipe: str, **arguments: Any) -> ifcopenshell.file:
    """Run one IfcPatch recipe and return the patched model."""
    import ifcpatch

    module = importlib.import_module(f"ifcpatch.recipes.{recipe}")
    patcher = module.Patcher(file, logging.getLogger("IFCPatch"), **arguments)
    # IfcOpenShell 0.8.5 converts length units assuming every unit has a UnitType;
    # a currency (IfcMonetaryUnit, e.g. CHF) has none: it is left out while converting.
    put_aside = _units_without_type(file) if recipe == "ConvertLengthUnit" else []
    try:
        # some recipes print a line per entity (Migrate: millions): kept off the console
        with contextlib.redirect_stdout(io.StringIO()):
            patcher.patch()
    finally:
        if put_aside:
            _restore_units(file, put_aside)
    output = ifcpatch.BasePatcher.get_output(patcher)
    if not isinstance(output, ifcopenshell.file):
        raise ValueError(f"{recipe} did not return a model")
    if put_aside and output is not file:
        _restore_units(output, [output.add(unit) for unit in put_aside])
    return output


def _units_without_type(file: ifcopenshell.file) -> list[ifcopenshell.entity_instance]:
    """Take units without a UnitType (currencies) out of the unit assignment, return them."""
    assignment = _unit_assignment(file)
    if assignment is None:
        return []
    aside = [u for u in assignment.Units if not hasattr(u, "UnitType")]
    if aside:
        assignment.Units = [u for u in assignment.Units if hasattr(u, "UnitType")]
    return aside


def _unit_assignment(file: ifcopenshell.file) -> ifcopenshell.entity_instance | None:
    return next(iter(file.by_type("IfcUnitAssignment")), None)  # a model may have none


def _restore_units(file: ifcopenshell.file, units: list[ifcopenshell.entity_instance]) -> None:
    assignment = _unit_assignment(file)
    if assignment is not None and units:
        missing = [u for u in units if u not in assignment.Units]
        assignment.Units = [*assignment.Units, *missing]


def to_model_units(file: ifcopenshell.file, metres: float) -> float:
    """Metres -> the model's length unit (IfcPatch expects project units)."""
    return float(metres) / ifcopenshell.util.unit.calculate_unit_scale(file)


def _docs(recipe: str) -> str:
    return f"{DOCS}/{recipe}/index.html"


# --- Friendly nodes -------------------------------------------------------------


@register_node
class MoveRotateModel(Node):
    type_id = "patch.move_rotate"
    label = "Move & Rotate Model"
    category = CATEGORY
    description = (
        "Moves the whole model by x / y / z (metres) and turns it in plan around "
        "the origin (degrees, anticlockwise). Useful when a model sits at the wrong "
        "place or angle compared to the others."
    )
    docs_url = _docs("OffsetObjectPlacements")
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("x", PortType.NUMBER, "Move in X, metres", default=0),
        Port("y", PortType.NUMBER, "Move in Y, metres", default=0),
        Port("z", PortType.NUMBER, "Move in Z, metres", default=0),
        Port("angle", PortType.NUMBER, "Turn in plan, degrees anticlockwise", default=0),
        Port(
            "rotate_first",
            PortType.BOOLEAN,
            "Turn first, then move (otherwise move first)",
            default=True,
            optional=True,
        ),
    ]
    outputs = [Port("file", PortType.IFC_FILE, passthrough=True)]

    def run(
        self,
        file: ifcopenshell.file,
        x: float,
        y: float,
        z: float,
        angle: float,
        rotate_first: bool | None = True,
    ) -> dict[str, Any]:
        moved = run_recipe(
            file,
            "OffsetObjectPlacements",
            x=to_model_units(file, x or 0),
            y=to_model_units(file, y or 0),
            z=to_model_units(file, z or 0),
            should_rotate_first=rotate_first is not False,
            ax=float(angle) if angle else "",
        )
        return {"file": moved}


@register_node
class MergeModels(Node):
    type_id = "patch.merge"
    label = "Merge Models"
    category = CATEGORY
    description = (
        "Copies the other models into the first one (e.g. architecture + building "
        "services). Lengths are converted to the first model's unit. Sites, "
        "buildings and storeys are not combined."
    )
    docs_url = _docs("MergeProjects")
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE, "The main model"),
        Port("others", PortType.IFC_FILE, "Models to copy into it", access=Access.LIST),
    ]
    outputs = [Port("file", PortType.IFC_FILE, passthrough=True)]

    def run(self, file: ifcopenshell.file, others: Any) -> dict[str, Any]:
        models = [m for m in (others if isinstance(others, list) else [others]) if m is not None]
        if any(m.schema != file.schema for m in models):
            schemas = sorted({file.schema, *(m.schema for m in models)})
            raise ValueError(
                f"The models use different IFC schemas ({', '.join(schemas)}). "
                "Use 'Change IFC Schema' first if you really want to convert one."
            )
        merged = run_recipe(file, "MergeProjects", filepaths=models)
        _merge_duplicate_applications(merged)
        return {"file": merged}


def _merge_duplicate_applications(file: ifcopenshell.file) -> None:
    """One IfcApplication per program: the schema says they must be unique.

    After merging two models that were both made with the same program, the
    model would contain the same application twice (invalid in IFC2X3).
    """
    for key in (
        lambda a: a.ApplicationIdentifier,
        lambda a: (a.ApplicationFullName, a.Version),
    ):
        kept: dict[Any, ifcopenshell.entity_instance] = {}
        for application in file.by_type("IfcApplication"):
            original = kept.setdefault(key(application), application)
            if original != application:
                ifcopenshell.util.element.replace_element(application, original)
                file.remove(application)


@register_node
class ExtractElements(Node):
    type_id = "patch.extract"
    label = "Extract to New Model"
    category = CATEGORY
    description = (
        "Makes a new model with only the elements that match the query (e.g. "
        "'IfcWall, IfcSlab'), together with their storeys, types and properties."
    )
    docs_url = _docs("ExtractElements")
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port(
            "query",
            PortType.STRING,
            "Selector query, same as in Select Elements",
            default="IfcWall",
        ),
    ]
    outputs = [Port("file", PortType.IFC_FILE, "The new model"), Port("count", PortType.NUMBER)]

    def run(self, file: ifcopenshell.file, query: str) -> dict[str, Any]:
        extracted = run_recipe(file, "ExtractElements", query=query)
        return {"file": extracted, "count": len(extracted.by_type("IfcElement"))}


@register_node
class ConvertLengthUnit(Node):
    type_id = "patch.convert_unit"
    label = "Convert Length Unit"
    category = CATEGORY
    description = "Rewrites every length of the model in another unit (e.g. millimetres)."
    docs_url = _docs("ConvertLengthUnit")
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("unit", PortType.STRING, default="METER", options=LENGTH_UNITS),
    ]
    outputs = [Port("file", PortType.IFC_FILE, "The converted model")]

    def run(self, file: ifcopenshell.file, unit: str) -> dict[str, Any]:
        return {"file": run_recipe(file, "ConvertLengthUnit", unit=unit)}


@register_node
class RegenerateGlobalIds(Node):
    type_id = "patch.new_global_ids"
    label = "New GlobalIds"
    category = CATEGORY
    description = (
        "Gives elements new GlobalIds, e.g. after copying a model, so two models "
        "never share an id. 'Only duplicates' keeps all ids that are already unique."
    )
    docs_url = _docs("RegenerateGlobalIds")
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("only_duplicates", PortType.BOOLEAN, default=True),
    ]
    outputs = [Port("file", PortType.IFC_FILE, passthrough=True)]

    def run(self, file: ifcopenshell.file, only_duplicates: bool) -> dict[str, Any]:
        patched = run_recipe(file, "RegenerateGlobalIds", only_duplicates=bool(only_duplicates))
        return {"file": patched}


@register_node
class ChangeSchema(Node):
    type_id = "patch.change_schema"
    label = "Change IFC Schema"
    category = CATEGORY
    description = (
        "Converts the model to another IFC version (experimental). Upgrading "
        "IFC2X3 -> IFC4 works best; information can get lost, so check the result."
    )
    docs_url = _docs("Migrate")
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("schema", PortType.STRING, default="IFC4", options=("IFC2X3", "IFC4", "IFC4X3")),
    ]
    outputs = [
        Port("file", PortType.IFC_FILE, "The converted model"),
        Port("schema", PortType.STRING),
    ]

    def run(self, file: ifcopenshell.file, schema: str) -> dict[str, Any]:
        if file.schema == schema:
            return {"file": file, "schema": schema}
        try:
            migrated = run_recipe(file, "Migrate", schema=schema)
        except RuntimeError as exc:
            if "Entity with name '' not found" not in str(exc):
                raise
            raise ValueError(_no_counterpart(file, schema)) from exc
        return {"file": migrated, "schema": migrated.schema}


def _no_counterpart(file: ifcopenshell.file, schema: str) -> str:
    """Why IfcOpenShell can't migrate the model: classes the target schema lacks."""
    import ifcopenshell.util.schema

    mapping = ifcopenshell.util.schema.Migrator().class_4_to_2x3 if schema == "IFC2X3" else {}
    lacking = sorted(c for c in file.wrapped_data.types() if mapping.get(c, c) == "")
    example = ", ".join(lacking[:6]) + (" ..." if len(lacking) > 6 else "")
    return (
        f"IfcOpenShell can't convert this model to {schema}: {schema} has no counterpart "
        f"for some of its classes ({example or 'unknown'}), e.g. tessellated shapes"
    )


# --- One advanced node per recipe -----------------------------------------------------

# Recipes that need a file path on disk, write files or a database themselves,
# or need extra packages. They don't fit a node that gets a model on a wire.
SKIPPED_RECIPES = {
    "AGS2IFC",
    "ExtractPropertiesToSQLite",
    "FixArchiCADToRevitSpaces",
    "FixRevit2025TINs",
    "FixRevitTINs",
    "Ifc2Sql",
    "SplitByBuildingStorey",
}


def iter_recipes() -> Iterator[tuple[str, Any]]:
    """(name, Patcher class) of every recipe that works on a model from a wire."""
    try:
        import ifcpatch.recipes
    except ImportError:
        logger.info("ifcpatch is not installed: no patch recipe nodes")
        return
    for module in pkgutil.iter_modules(ifcpatch.recipes.__path__):
        if module.name in SKIPPED_RECIPES:
            continue
        try:
            patcher = importlib.import_module(f"ifcpatch.recipes.{module.name}").Patcher
        except Exception:  # an optional dependency of one recipe is missing
            logger.info("Skipping ifcpatch recipe %s", module.name, exc_info=True)
            continue
        params = list(inspect.signature(patcher.__init__).parameters.values())[3:]
        if any(p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in params):
            continue  # takes free arguments: no clear inputs
        yield module.name, patcher


def _recipe_summary(patcher: Any) -> str:
    doc = inspect.getdoc(patcher.__init__) or inspect.getdoc(patcher) or ""
    return doc.split("\n\n")[0].replace("\n", " ").strip()


def node_class_from_recipe(name: str, patcher: Any) -> type[Node]:
    """A node that runs one IfcPatch recipe on the model."""
    params = list(inspect.signature(patcher.__init__).parameters.values())[3:]
    inputs = [Port("file", PortType.IFC_FILE)]
    for param in params:
        hint = _annotation_to_text(param.annotation)
        port_type, access = port_type_from_hint(hint)
        options = literal_options(hint)
        has_default = param.default is not inspect.Parameter.empty
        default = param.default if has_default else None
        if port_type == PortType.NUMBER and isinstance(default, str):
            default = float(default) if default else None  # recipes write numbers as "0"
        inputs.append(
            Port(
                param.name,
                port_type,
                hint,
                default=default,
                optional=has_default,
                access=access,
                options=tuple(options) if options else None,
            )
        )

    def run(self: Node, file: ifcopenshell.file, **kwargs: Any) -> dict[str, Any]:
        arguments = {k: v for k, v in kwargs.items() if v is not None}
        return {"file": run_recipe(file, name, **arguments)}

    words = "".join(f" {c}" if c.isupper() and i else c for i, c in enumerate(name)).strip()
    attrs = {
        "type_id": f"patch.recipe.{name}",
        "label": words,
        "category": "IfcOpenShell patch / recipes",
        "description": f"{_recipe_summary(patcher)}\n\nifcpatch.recipes.{name}".strip(),
        "docs_url": _docs(name),
        "inputs": inputs,
        "outputs": [Port("file", PortType.IFC_FILE, "The patched model")],
        "has_side_effects": True,
        "run": run,
        "__module__": __name__,
    }
    return type(f"Patch{name}", (Node,), attrs)


def register_patch_recipes(registry: NodeRegistry) -> int:
    """Register one node per IfcPatch recipe. Returns how many were added."""
    added = 0
    for name, patcher in iter_recipes():
        try:
            node_cls = node_class_from_recipe(name, patcher)
        except Exception:
            logger.warning("Could not create a node for recipe %s", name, exc_info=True)
            continue
        if node_cls.type_id not in registry:
            registry.register(node_cls)
            added += 1
    return added


__all__ = ["register_patch_recipes", "run_recipe", "to_model_units"]
