# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Hand-written IFC nodes with friendly names and ports.

These cover the most common tasks. Everything else in IfcOpenShell is
available through the generated nodes (see generated.py).

Rule from the project: never convert the IFC schema silently. The schema
(IFC2X3 / IFC4 / IFC4X3) is always shown as an output so the user sees it.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.util.element
import ifcopenshell.util.selector

from ifcwizard import owner, sources, words
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.workspace import resolve

SCHEMAS = ("IFC2X3", "IFC4", "IFC4X3")
DOCS = "https://docs.ifcopenshell.org/autoapi/ifcopenshell"


def write_property(
    file: ifcopenshell.file,
    element: ifcopenshell.entity_instance,
    pset: str,
    prop: str,
    value: Any,
) -> None:
    """Set one property, creating the property set on the element if needed.

    ``Qto_...`` names are quantity sets and are written as quantities.
    """
    existing = ifcopenshell.util.element.get_pset(element, pset, should_inherit=False)
    if existing:
        pset_entity = file.by_id(existing["id"])
    elif pset.startswith("Qto_"):
        pset_entity = ifcopenshell.api.pset.add_qto(file, product=element, name=pset)
    else:
        pset_entity = ifcopenshell.api.pset.add_pset(file, product=element, name=pset)
    if pset_entity.is_a("IfcElementQuantity"):
        ifcopenshell.api.pset.edit_qto(file, qto=pset_entity, properties={prop: value})
    else:
        ifcopenshell.api.pset.edit_pset(file, pset=pset_entity, properties={prop: value})


# --- Files --------------------------------------------------------------------


@register_node
class LoadIfc(Node):
    type_id = "ifc.load"
    label = "Load IFC"
    category = "IFC / File"
    description = "Opens an .ifc file from disk."
    docs_url = f"{DOCS}/index.html"
    file_inputs = ("path",)
    inputs = [
        Port(
            "path",
            PortType.STRING,
            description="The .ifc file (pick it with 📂)",
            widget="file",
            accept=".ifc",
        )
    ]
    outputs = [Port("file", PortType.IFC_FILE), Port("schema", PortType.STRING)]

    def run(self, path: str) -> dict[str, Any]:
        file_path = resolve(path)  # relative paths = inside the workspace
        if not file_path.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")
        model = ifcopenshell.open(str(file_path))
        sources.remember(model, file_path)  # the 3D view can use the file instead of new text
        return {"file": model, "schema": model.schema}


@register_node
class NewIfc(Node):
    type_id = "ifc.new"
    label = "New IFC"
    category = "IFC / File"
    description = "Creates an empty IFC model in the chosen schema."
    inputs = [Port("schema", PortType.STRING, default="IFC4", options=SCHEMAS)]
    outputs = [Port("file", PortType.IFC_FILE), Port("schema", PortType.STRING)]

    def run(self, schema: str) -> dict[str, Any]:
        model = ifcopenshell.file(schema=schema)
        return {"file": model, "schema": model.schema}


@register_node
class SaveIfc(Node):
    type_id = "ifc.save"
    label = "Save IFC"
    category = "IFC / File"
    description = "Writes the model to an .ifc file."
    has_side_effects = True  # always run, never take the result from the cache
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("path", PortType.STRING, default="model.ifc", widget="output_file"),
    ]
    outputs = [Port("path", PortType.STRING)]

    def run(self, file: ifcopenshell.file, path: str) -> dict[str, Any]:
        file_path = resolve(path)  # relative paths = inside the workspace
        owner.fill_missing(file)  # IFC2X3: every object needs an owner history
        file.write(str(file_path))
        return {"path": file_path.name}


# --- Query --------------------------------------------------------------------


# Offered in the query field (any other query can be typed); names: words.json.
SUGGESTED_CLASSES = [
    "IfcWall", "IfcSlab", "IfcRoof", "IfcColumn", "IfcBeam", "IfcDoor", "IfcWindow",
    "IfcStair", "IfcRailing", "IfcCurtainWall", "IfcCovering", "IfcSpace",
    "IfcBuildingElementProxy", "IfcElement",
]  # fmt: skip


@register_node
class SelectElements(Node):
    type_id = "ifc.select"
    label = "Select Elements"
    category = "IFC / Query"
    description = (
        "Finds elements with the IfcOpenShell selector syntax, "
        "e.g. 'IfcWall, Pset_WallCommon.IsExternal=TRUE'. Everyday words work "
        "too: 'Wände', 'doors', 'fenêtres'."
    )
    docs_url = "https://docs.ifcopenshell.org/ifcopenshell-python/selector_syntax.html"
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port(
            "query",
            PortType.STRING,
            default="IfcWall",
            options=SUGGESTED_CLASSES,
            widget="suggest",  # suggestions, but any query can be typed
        ),
    ]
    outputs = [Port("elements", PortType.ELEMENT), Port("count", PortType.NUMBER)]

    def run(self, file: ifcopenshell.file, query: str) -> dict[str, Any]:
        try:
            found = ifcopenshell.util.selector.filter_elements(file, words.to_query(query))
        except Exception as exc:  # the selector's parser (lark) doesn't understand it
            if not type(exc).__module__.startswith("lark"):
                raise
            raise ValueError(
                f"'{query}' is not a query Select Elements understands. Type an IFC class "
                "such as IfcWall or IfcSlab, or a word such as walls, Wände, murs."
            ) from exc
        # Sort by step id so the order is the same on every run (reproducible).
        elements = sorted(found, key=lambda e: e.id())
        return {"elements": elements, "count": len(elements)}


@register_node
class ElementInfo(Node):
    type_id = "ifc.element_info"
    label = "Element Info"
    category = "IFC / Query"
    description = "Basic information about an element."
    inputs = [Port("element", PortType.ELEMENT)]
    outputs = [
        Port("global_id", PortType.STRING),
        Port("ifc_class", PortType.STRING),
        Port("name", PortType.STRING),
        Port("type", PortType.ELEMENT, description="The element type (IfcWallType, ...)"),
    ]

    def run(self, element: ifcopenshell.entity_instance) -> dict[str, Any]:
        return {
            "global_id": getattr(element, "GlobalId", None),
            "ifc_class": element.is_a(),
            "name": getattr(element, "Name", None),
            "type": ifcopenshell.util.element.get_type(element),
        }


@register_node
class GetProperty(Node):
    type_id = "ifc.get_property"
    label = "Get Property"
    category = "IFC / Properties"
    description = "Reads one property (or quantity) value. Inherits values from the type."
    docs_url = f"{DOCS}/util/element/index.html"
    inputs = [
        Port("element", PortType.ELEMENT),
        Port("pset", PortType.STRING, default="Pset_WallCommon"),
        Port("property", PortType.STRING, default="IsExternal"),
    ]
    outputs = [Port("value", PortType.ANY)]

    def run(
        self, element: ifcopenshell.entity_instance, pset: str, property: str
    ) -> dict[str, Any]:  # noqa: A002
        return {"value": ifcopenshell.util.element.get_pset(element, pset, property)}


@register_node
class GetPsets(Node):
    type_id = "ifc.get_psets"
    label = "Get All Psets"
    category = "IFC / Properties"
    description = "All property and quantity sets of an element as a dictionary."
    inputs = [Port("element", PortType.ELEMENT)]
    outputs = [Port("psets", PortType.DICT)]

    def run(self, element: ifcopenshell.entity_instance) -> dict[str, Any]:
        return {"psets": ifcopenshell.util.element.get_psets(element)}


# --- Edit ---------------------------------------------------------------------


@register_node
class SetProperty(Node):
    type_id = "ifc.set_property"
    label = "Set Property"
    category = "IFC / Properties"
    description = (
        "Writes a property value on all given elements. Creates the property set "
        "if needed. Give one value for all, or a list with one value per element. "
        "None values are skipped."
    )
    docs_url = f"{DOCS}/api/pset/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        # LIST access: we edit all elements in one run and return ONE file,
        # so a following "Save IFC" runs once (not once per element).
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("pset", PortType.STRING, default="Pset_WallCommon"),
        Port("property", PortType.STRING, default="IsExternal"),
        Port("value", PortType.ANY, access=Access.LIST),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        elements: Any,
        pset: str,
        property: str,  # noqa: A002
        value: Any,
    ) -> dict[str, Any]:
        items = elements if isinstance(elements, list) else [elements]
        values = value if isinstance(value, list) else [value] * len(items)
        if not values and items:
            raise ValueError("No value given")
        # NOTE: this changes the model in place. Connect the "file" output to
        # the next node (e.g. Save IFC) so the order of execution is clear.
        # A copy-on-write strategy is on the roadmap (docs/ROADMAP.md).
        for index, element in enumerate(items):
            # Longest list: if there are fewer values than elements, repeat the last.
            item_value = values[min(index, len(values) - 1)]
            if item_value is None:
                # Empty cell (e.g. element not found in Excel): leave the
                # property untouched instead of deleting it.
                continue
            write_property(file, element, pset, property, item_value)
        return {"elements": items, "file": file}


@register_node
class SetPsets(Node):
    type_id = "ifc.set_psets"
    label = "Set Psets"
    category = "IFC / Properties"
    description = (
        "Writes whole property sets on elements, e.g. the 'psets' of Deconstruct "
        "Element (copies properties from one element to others) or the "
        "'quantities' of Calculate Quantities. One dictionary for all, or one per element."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port(
            "psets",
            PortType.DICT,
            access=Access.LIST,
            description='{"Pset_X": {"Prop": value}} or {"Pset_X.Prop": value}',
        ),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(self, file: ifcopenshell.file, elements: Any, psets: Any) -> dict[str, Any]:
        from ifcwizard.nodes.elements import iter_properties  # avoid an import cycle

        items = elements if isinstance(elements, list) else [elements]
        values = psets if isinstance(psets, list) else [psets]
        for index, element in enumerate(items):
            data = values[min(index, len(values) - 1)] if values else None
            for pset, prop, value in iter_properties(data):
                write_property(file, element, pset, prop, value)
        return {"elements": items, "file": file}


@register_node
class ElementsToGlobalIds(Node):
    """Turns elements into their GlobalIds, e.g. to highlight them in the 3D view."""

    type_id = "ifc.global_ids"
    label = "GlobalIds"
    category = "IFC / Query"
    description = "The GlobalId of every element (for export or 3D highlighting)."
    inputs = [Port("elements", PortType.ELEMENT, access=Access.LIST)]
    outputs = [Port("global_ids", PortType.STRING)]

    def run(self, elements: list[ifcopenshell.entity_instance]) -> dict[str, Any]:
        items = elements if isinstance(elements, list) else [elements]
        return {"global_ids": [getattr(e, "GlobalId", None) for e in items]}
