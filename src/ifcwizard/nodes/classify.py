# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Types, materials and classifications (e.g. eBKP-H, Uniclass, OmniClass).

IfcOpenShell modules covered here: ``api.type``, ``api.material``,
``api.classification`` and ``util.classification``.

All "assign" nodes take a list of elements and return ONE model, so a
following Save IFC runs once. Materials and classification systems are
looked up by name and only created if they don't exist yet.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell
import ifcopenshell.api.classification
import ifcopenshell.api.material
import ifcopenshell.api.root
import ifcopenshell.api.type
import ifcopenshell.util.classification

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.nodes.elements import create_entity

DOCS = "https://docs.ifcopenshell.org/autoapi/ifcopenshell/api"


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _per_element(value: Any, count: int) -> list[Any]:
    """One value per element: a single value is repeated, a short list repeats its last."""
    values = _as_list(value)
    if not values:
        return [None] * count
    return [values[min(i, len(values) - 1)] for i in range(count)]


def _reference_id(reference: ifcopenshell.entity_instance) -> str | None:
    # IFC4+: Identification, IFC2X3: ItemReference
    return getattr(reference, "Identification", None) or getattr(reference, "ItemReference", None)


def _fix_ifc2x3_classification(
    file: ifcopenshell.file, classification: ifcopenshell.entity_instance
) -> None:
    """Make a classification system valid in IFC2X3.

    * Source and Edition are required there (optional in IFC4+).
    * IfcOpenShell links the system to the project with a relation, which is
      right in IFC4 but not allowed in IFC2X3 (only codes may be linked).
    """
    classification.Source = classification.Source or "unknown"
    classification.Edition = classification.Edition or "unknown"
    for rel in file.by_type("IfcRelAssociatesClassification"):
        if rel.RelatingClassification == classification:
            file.remove(rel)


# --- Types --------------------------------------------------------------------


@register_node
class CreateType(Node):
    type_id = "ifc.create_type"
    label = "Create Type"
    category = "IFC / Classify"
    description = "Creates an element type, e.g. IfcWallType 'Concrete 30 cm'."
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("ifc_class", PortType.STRING, default="IfcWallType"),
        Port("name", PortType.STRING, default="Type A"),
    ]
    outputs = [Port("type", PortType.ELEMENT), Port("file", PortType.IFC_FILE, passthrough=True)]

    def run(self, file: ifcopenshell.file, ifc_class: str, name: str) -> dict[str, Any]:
        element_type = create_entity(file, ifc_class, name)
        if not element_type.is_a("IfcTypeObject"):
            raise ValueError(f"{ifc_class} is not a type class (e.g. use IfcWallType)")
        return {"type": element_type, "file": file}


@register_node
class AssignType(Node):
    type_id = "ifc.assign_type"
    label = "Assign Type"
    category = "IFC / Classify"
    description = (
        "Gives elements a type. Properties of the type are then inherited "
        "(Get Property shows them)."
    )
    docs_url = f"{DOCS}/type/assign_type/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("type", PortType.ELEMENT),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        elements: Any,
        type: ifcopenshell.entity_instance,  # noqa: A002
    ) -> dict[str, Any]:
        items = [e for e in _as_list(elements) if e is not None]
        if items:
            ifcopenshell.api.type.assign_type(file, related_objects=items, relating_type=type)
        return {"elements": items, "file": file}


# --- Materials ----------------------------------------------------------------


@register_node
class AssignMaterial(Node):
    type_id = "ifc.assign_material"
    label = "Assign Material"
    category = "IFC / Classify"
    description = (
        "Gives elements a material by name, e.g. 'Concrete C30/37'. One name for "
        "all or one per element. The material is created if it doesn't exist; "
        "an existing material of the element is replaced."
    )
    docs_url = f"{DOCS}/material/assign_material/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("material", PortType.STRING, access=Access.LIST, default="Concrete"),
        Port("category", PortType.STRING, optional=True, description="e.g. concrete, wood, steel"),
    ]
    outputs = [
        Port("materials", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self, file: ifcopenshell.file, elements: Any, material: Any, category: str | None
    ) -> dict[str, Any]:
        items = [e for e in _as_list(elements) if e is not None]
        by_name = {m.Name: m for m in file.by_type("IfcMaterial")}
        groups: dict[str, list[ifcopenshell.entity_instance]] = {}
        for element, name in zip(items, _per_element(material, len(items)), strict=True):
            if name not in (None, ""):
                groups.setdefault(str(name), []).append(element)
        used = []
        for name, products in groups.items():
            entity = by_name.get(name) or ifcopenshell.api.material.add_material(
                file, name=name, category=category or None
            )
            by_name[name] = entity
            ifcopenshell.api.material.assign_material(
                file, products=products, type="IfcMaterial", material=entity
            )
            used.append(entity)
        return {"materials": used, "file": file}


# --- Classification -----------------------------------------------------------


@register_node
class AddClassification(Node):
    type_id = "ifc.add_classification"
    label = "Classify"
    category = "IFC / Classify"
    description = (
        "Adds a classification code to elements, e.g. system 'eBKP-H', code "
        "'C 2.1', name 'Exterior wall'. Codes and names can be lists (one per "
        "element, e.g. from Excel)."
    )
    docs_url = f"{DOCS}/classification/add_reference/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("system", PortType.STRING, default="eBKP-H"),
        Port("code", PortType.STRING, access=Access.LIST, default="C 2.1"),
        Port("name", PortType.STRING, access=Access.LIST, optional=True),
        Port("source", PortType.STRING, optional=True, description="publisher, e.g. CRB"),
        Port("edition", PortType.STRING, optional=True, description="e.g. 2020"),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        elements: Any,
        system: str,
        code: Any,
        name: Any,
        source: str | None = None,
        edition: str | None = None,
    ) -> dict[str, Any]:
        items = [e for e in _as_list(elements) if e is not None]
        classification = next(
            (c for c in file.by_type("IfcClassification") if c.Name == system), None
        ) or ifcopenshell.api.classification.add_classification(file, classification=system)
        if source:
            classification.Source = source
        if edition:
            classification.Edition = edition
        if file.schema == "IFC2X3":
            _fix_ifc2x3_classification(file, classification)
        groups: dict[tuple[str, str | None], list[ifcopenshell.entity_instance]] = {}
        codes, names = _per_element(code, len(items)), _per_element(name, len(items))
        for element, item_code, item_name in zip(items, codes, names, strict=True):
            if item_code not in (None, ""):
                key = (str(item_code), str(item_name) if item_name is not None else None)
                groups.setdefault(key, []).append(element)
        for (item_code, item_name), products in groups.items():
            ifcopenshell.api.classification.add_reference(
                file,
                products=products,
                identification=item_code,
                name=item_name,
                classification=classification,
            )
        return {"elements": items, "file": file}


@register_node
class GetClassification(Node):
    type_id = "ifc.get_classification"
    label = "Get Classification"
    category = "IFC / Classify"
    description = "Classification codes of an element (also inherited from its type)."
    inputs = [
        Port("element", PortType.ELEMENT),
        Port("system", PortType.STRING, optional=True, description="only this system"),
    ]
    outputs = [
        Port("code", PortType.STRING, description="first code"),
        Port("codes", PortType.STRING),
        Port("names", PortType.STRING),
        Port("systems", PortType.STRING),
    ]

    def run(self, element: ifcopenshell.entity_instance, system: str | None) -> dict[str, Any]:
        # get_references also returns the codes inherited from the element's type
        references = sorted(
            ifcopenshell.util.classification.get_references(element), key=lambda r: r.id()
        )
        rows = []
        for reference in references:
            source = ifcopenshell.util.classification.get_classification(reference)
            source_name = getattr(source, "Name", None)
            if system and source_name != system:
                continue
            rows.append((_reference_id(reference), reference.Name, source_name))
        return {
            "code": rows[0][0] if rows else None,
            "codes": [r[0] for r in rows],
            "names": [r[1] for r in rows],
            "systems": [r[2] for r in rows],
        }


# --- IFC class and classification tables ------------------------------------------


def _check_class(file: ifcopenshell.file, ifc_class: str) -> str:
    """The class name as the schema spells it; error if the schema doesn't know it."""
    schema = ifcopenshell.ifcopenshell_wrapper.schema_by_name(file.schema)
    try:
        declaration = schema.declaration_by_name(ifc_class.strip())
    except RuntimeError:
        raise ValueError(f"{ifc_class} does not exist in {file.schema}") from None
    return declaration.name()


@register_node
class ChangeClass(Node):
    """Gives elements another IFC class, e.g. IfcBuildingElementProxy -> IfcWall."""

    type_id = "ifc.change_class"
    label = "Change IFC Class"
    category = "IFC / Classify"
    description = (
        "Turns elements into another IFC class, e.g. proxies (IfcBuildingElementProxy) "
        "into IfcWall. Name, properties, shape, storey and GlobalId stay. Optional: "
        "a predefined type such as SOLIDWALL. Gives the new elements."
    )
    docs_url = f"{DOCS}/root/reassign_class/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("ifc_class", PortType.STRING, access=Access.LIST, default="IfcWall"),
        Port("predefined_type", PortType.STRING, access=Access.LIST, optional=True),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        elements: Any,
        ifc_class: Any,
        predefined_type: Any = None,
    ) -> dict[str, Any]:
        items = [e for e in _as_list(elements) if e is not None]
        classes = _per_element(ifc_class, len(items))
        types = _per_element(predefined_type, len(items))
        # Changing an element with a type also changes the type and its other elements
        # (IfcOpenShell keeps them matching): their old objects are gone then, so each
        # element is looked up again by its GlobalId, which stays.
        global_ids = [getattr(e, "GlobalId", None) for e in items]
        result = []
        for global_id, element, cls, predefined in zip(
            global_ids, items, classes, types, strict=True
        ):
            if global_id:
                element = file.by_guid(global_id)
            if cls in (None, ""):
                result.append(element)
                continue
            name = _check_class(file, str(cls))
            if element.is_a() == name and not predefined:
                result.append(element)
                continue
            result.append(
                ifcopenshell.api.root.reassign_class(
                    file,
                    product=element,
                    ifc_class=name,
                    predefined_type=str(predefined) if predefined else None,
                )
            )
        return {"elements": result, "file": file}


# Accepted column names (lower case) of a classification table, in DE / EN / FR.
_TABLE_COLUMNS = {
    "query": ("query", "abfrage", "selector", "requête", "requete", "wenn", "if", "class",
              "ifcclass", "ifc class", "klasse", "ifc-klasse", "classe"),
    "code": ("code", "identification", "nummer", "number", "kennung", "numéro", "numero"),
    "name": ("name", "bezeichnung", "title", "titel", "nom", "libellé", "libelle"),
    "system": ("system", "classification", "klassifikation", "système", "systeme"),
}  # fmt: skip


def _column(row: dict[str, Any], field: str) -> Any:
    for key, value in row.items():
        if str(key).strip().lower() in _TABLE_COLUMNS[field]:
            return value
    return None


@register_node
class ClassifyByTable(Node):
    """Classification codes by rules from a table: Query | Code | Name."""

    type_id = "ifc.classify_table"
    label = "Classify by Table"
    category = "IFC / Classify"
    description = (
        "Each row is a rule: Query | Code | Name (optional: System). Example: "
        "'IfcWall, Pset_WallCommon.IsExternal=TRUE' | C 2.1 | Aussenwand. Rows run "
        "from top to bottom; type them or paste them from Excel."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("rules", PortType.ANY, access=Access.LIST, description="Table with the rules"),
        Port("system", PortType.STRING, default="eBKP-H"),
    ]
    outputs = [
        Port("file", PortType.IFC_FILE, passthrough=True),
        Port("report", PortType.ANY, description="What each rule did (as a table)"),
    ]

    def run(self, file: ifcopenshell.file, rules: Any, system: str) -> dict[str, Any]:
        import ifcopenshell.util.selector

        report = []
        for number, row in enumerate(_as_list(rules), start=1):
            if not isinstance(row, dict):
                continue
            query, code = _column(row, "query"), _column(row, "code")
            name, row_system = _column(row, "name"), _column(row, "system") or system
            entry = {"Rule": number, "Query": query, "Code": code}
            if not (query and code not in (None, "")):
                report.append({**entry, "Elements": 0, "Status": "skipped: Query/Code missing"})
                continue
            try:
                found = ifcopenshell.util.selector.filter_elements(file, str(query))
            except Exception as exc:  # a typo in one rule must not stop the others
                report.append({**entry, "Elements": 0, "Status": f"invalid query: {exc}"})
                continue
            elements = sorted(found, key=lambda e: e.id())
            if elements:
                AddClassification(self.node_id).run(file, elements, str(row_system), code, name)
            report.append({**entry, "Elements": len(elements), "Status": "ok"})
        return {"file": file, "report": report}
