# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Attributes and the spatial structure (project > site > building > storeys).

IfcOpenShell modules covered here: ``api.attribute``, ``api.spatial``,
``api.aggregate`` and the matching ``util.element`` helpers.

Typical use::

    New IFC ─> Create Project (storeys: EG, OG1) ─ storeys ─> List Item ─> Create Element
"""

from __future__ import annotations

import re
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.attribute
import ifcopenshell.api.geometry
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.element
import ifcopenshell.util.unit
import numpy as np

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.nodes.elements import body_context, create_entity

DOCS = "https://docs.ifcopenshell.org/autoapi/ifcopenshell/api"


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _split(value: Any) -> list[Any]:
    """A list from a wire, or from typed text like "EG, OG1" or "0; 3.2"."""
    items = _as_list(value)
    if len(items) == 1 and isinstance(items[0], str):
        return [part.strip() for part in re.split(r"[,;\n]", items[0]) if part.strip()]
    return items


def _attribute_names(element: ifcopenshell.entity_instance) -> list[str]:
    return [element.attribute_name(i) for i in range(len(element))]


# --- Attributes ---------------------------------------------------------------


@register_node
class GetAttribute(Node):
    type_id = "ifc.get_attribute"
    label = "Get Attribute"
    category = "IFC / Query"
    description = "Reads a direct IFC attribute, e.g. Name, Description, ObjectType, Tag."
    inputs = [
        Port("element", PortType.ELEMENT),
        Port("attribute", PortType.STRING, default="Name"),
    ]
    outputs = [Port("value", PortType.ANY)]

    def run(self, element: ifcopenshell.entity_instance, attribute: str) -> dict[str, Any]:
        names = _attribute_names(element)
        if attribute not in names:
            raise ValueError(f"{element.is_a()} has no attribute '{attribute}'. Known: {names}")
        return {"value": getattr(element, attribute)}


@register_node
class SetAttribute(Node):
    type_id = "ifc.set_attribute"
    label = "Set Attribute"
    category = "IFC / Properties"
    description = (
        "Writes a direct IFC attribute (Name, Description, ObjectType, Tag, ...) on "
        "all given elements. One value for all, or one value per element."
    )
    docs_url = f"{DOCS}/attribute/edit_attributes/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("attribute", PortType.STRING, default="Name"),
        Port("value", PortType.ANY, access=Access.LIST),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self, file: ifcopenshell.file, elements: Any, attribute: str, value: Any
    ) -> dict[str, Any]:
        items = _as_list(elements)
        values = value if isinstance(value, list) else [value] * len(items)
        if not values and items:
            raise ValueError("No value given")
        for index, element in enumerate(items):
            item_value = values[min(index, len(values) - 1)]  # longest list
            if item_value is None:
                continue  # empty cell: leave the attribute as it is
            if attribute not in _attribute_names(element):
                raise ValueError(f"{element.is_a()} has no attribute '{attribute}'")
            ifcopenshell.api.attribute.edit_attributes(
                file, product=element, attributes={attribute: item_value}
            )
        return {"elements": items, "file": file}


# --- Spatial structure --------------------------------------------------------


@register_node
class CreateProject(Node):
    type_id = "ifc.create_project"
    label = "Create Project"
    category = "IFC / Structure"
    description = (
        "Sets up an empty model: project, units, site, building and storeys "
        "(names and elevations in metres). Then add elements with Create Element."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("project", PortType.STRING, default="Project"),
        Port("site", PortType.STRING, default="Site"),
        Port("building", PortType.STRING, default="Building"),
        Port("storeys", PortType.ANY, access=Access.LIST, default="EG, OG1"),
        Port(
            "elevations",
            PortType.ANY,
            access=Access.LIST,
            optional=True,
            description="metres, e.g. '0, 3.2'; empty = 3 m per storey",
        ),
    ]
    outputs = [
        Port("storeys", PortType.ELEMENT),
        Port("building", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        project: str,
        site: str,
        building: str,
        storeys: Any,
        elevations: Any,
    ) -> dict[str, Any]:
        if file.by_type("IfcProject"):
            raise ValueError("The model already has a project. Use it with Storeys instead.")
        create_entity(file, "IfcProject", project)
        ifcopenshell.api.unit.assign_unit(file)  # metre-based SI units (length in mm)
        body_context(file)
        scale = ifcopenshell.util.unit.calculate_unit_scale(file)
        site_el = create_entity(file, "IfcSite", site)
        building_el = create_entity(file, "IfcBuilding", building)
        ifcopenshell.api.aggregate.assign_object(
            file, products=[site_el], relating_object=file.by_type("IfcProject")[0]
        )
        ifcopenshell.api.aggregate.assign_object(
            file, products=[building_el], relating_object=site_el
        )
        heights = _split(elevations)
        created = []
        for index, name in enumerate(_split(storeys)):
            given = heights[index] if index < len(heights) else None
            elevation = float(given) if given is not None else 3.0 * index
            storey = create_entity(file, "IfcBuildingStorey", str(name))
            storey.Elevation = elevation / scale  # attribute is in model units
            matrix = np.eye(4)
            matrix[2, 3] = elevation
            ifcopenshell.api.geometry.edit_object_placement(file, product=storey, matrix=matrix)
            ifcopenshell.api.aggregate.assign_object(
                file, products=[storey], relating_object=building_el
            )
            created.append(storey)
        return {"storeys": created, "building": building_el, "file": file}


@register_node
class Storeys(Node):
    type_id = "ifc.storeys"
    label = "Storeys"
    category = "IFC / Structure"
    description = "All storeys of the model, from the lowest to the highest."
    inputs = [Port("file", PortType.IFC_FILE)]
    outputs = [
        Port("storeys", PortType.ELEMENT),
        Port("names", PortType.STRING),
        Port("elevations", PortType.NUMBER, description="metres"),
    ]

    def run(self, file: ifcopenshell.file) -> dict[str, Any]:
        scale = ifcopenshell.util.unit.calculate_unit_scale(file)
        storeys = sorted(
            file.by_type("IfcBuildingStorey"), key=lambda s: ((s.Elevation or 0.0), s.id())
        )
        return {
            "storeys": storeys,
            "names": [s.Name for s in storeys],
            "elevations": [(s.Elevation or 0.0) * scale for s in storeys],
        }


@register_node
class ElementsInContainer(Node):
    type_id = "ifc.contents"
    label = "Elements in Storey"
    category = "IFC / Structure"
    description = (
        "All elements in a storey, space or building. 'recursive' also includes "
        "the elements of storeys and spaces inside it."
    )
    inputs = [
        Port("container", PortType.ELEMENT),
        Port("recursive", PortType.BOOLEAN, default=True, optional=True),
    ]
    outputs = [Port("elements", PortType.ELEMENT), Port("count", PortType.NUMBER)]

    def run(self, container: ifcopenshell.entity_instance, recursive: bool) -> dict[str, Any]:
        if recursive:
            found = ifcopenshell.util.element.get_decomposition(container, is_recursive=True)
        else:
            found = ifcopenshell.util.element.get_contained(container)
        elements = sorted(found, key=lambda e: e.id())
        return {"elements": elements, "count": len(elements)}


@register_node
class AssignContainer(Node):
    type_id = "ifc.assign_container"
    label = "Move to Storey"
    category = "IFC / Structure"
    description = "Puts elements into a storey or space (removes them from the old one)."
    docs_url = f"{DOCS}/spatial/assign_container/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("container", PortType.ELEMENT, description="Storey or space"),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self, file: ifcopenshell.file, elements: Any, container: ifcopenshell.entity_instance
    ) -> dict[str, Any]:
        items = [e for e in _as_list(elements) if e is not None]
        if items:
            ifcopenshell.api.spatial.assign_container(
                file, products=items, relating_structure=container
            )
        return {"elements": items, "file": file}
