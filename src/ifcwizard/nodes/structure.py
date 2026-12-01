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
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.placement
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


# --- Storey names and sorting -------------------------------------------------


def storey_elevation(storey: ifcopenshell.entity_instance, scale: float) -> float:
    """Height of a storey in metres: its Elevation, or else the height of its placement."""
    if getattr(storey, "Elevation", None) is not None:
        return float(storey.Elevation) * scale
    if storey.ObjectPlacement is not None:
        matrix = ifcopenshell.util.placement.get_local_placement(storey.ObjectPlacement)
        return float(matrix[2, 3]) * scale
    return 0.0


def _sorted_storeys(file: ifcopenshell.file) -> list[tuple[float, ifcopenshell.entity_instance]]:
    scale = ifcopenshell.util.unit.calculate_unit_scale(file)
    storeys = [(storey_elevation(s, scale), s) for s in file.by_type("IfcBuildingStorey")]
    return sorted(storeys, key=lambda pair: (pair[0], pair[1].id()))


# Naming schemes: number of the storey (0 = ground floor, -1 = first basement)
# -> (Name, LongName).
STOREY_SCHEMES = ("EG, 1.OG, 1.UG", "EG, OG1, UG1", "00, 01, -01", "Level 0, Level 1, Level -1")


def storey_name(number: int, scheme: str) -> tuple[str, str]:
    """Short and long name of storey ``number`` in a naming scheme."""
    n = abs(number)
    if scheme == STOREY_SCHEMES[3]:
        long = "Ground floor" if number == 0 else f"Level {n}" if number > 0 else f"Basement {n}"
        return f"Level {number}", long
    if number == 0:
        long = "Erdgeschoss"
    else:
        long = f"{n}. {'Obergeschoss' if number > 0 else 'Untergeschoss'}"
    if scheme == STOREY_SCHEMES[0]:
        short = "EG" if number == 0 else f"{n}.{'OG' if number > 0 else 'UG'}"
    elif scheme == STOREY_SCHEMES[1]:
        short = "EG" if number == 0 else f"{'OG' if number > 0 else 'UG'}{n}"
    elif scheme == STOREY_SCHEMES[2]:
        short = f"{'-' if number < 0 else ''}{n:02d}"
    else:
        raise ValueError(f"Unknown naming scheme '{scheme}'")
    return short, long


@register_node
class NameStoreys(Node):
    """Renames all storeys by their height, e.g. 1.UG, EG, 1.OG, 2.OG."""

    type_id = "ifc.name_storeys"
    label = "Name Storeys"
    category = "IFC / Structure"
    description = (
        "Gives all storeys consistent names, from the lowest to the highest: "
        "e.g. 1.UG, EG, 1.OG, 2.OG. The ground floor (EG) is the storey closest "
        "to 'ground' (metres). Or type your own names in 'names' (lowest first). "
        "'long names' also writes e.g. 'Erdgeschoss' into LongName."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("scheme", PortType.STRING, default=STOREY_SCHEMES[0], options=STOREY_SCHEMES),
        Port("ground", PortType.NUMBER, "Height of the ground floor in metres", default=0.0),
        Port("long_names", PortType.BOOLEAN, default=True),
        Port(
            "names",
            PortType.STRING,
            "Your own names, lowest storey first (instead of the scheme)",
            optional=True,
            access=Access.LIST,
        ),
    ]
    outputs = [
        Port("storeys", PortType.ELEMENT),
        Port("old_names", PortType.STRING),
        Port("new_names", PortType.STRING),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        scheme: str,
        ground: float,
        long_names: bool,
        names: Any = None,
    ) -> dict[str, Any]:
        pairs = _sorted_storeys(file)
        if not pairs:
            raise ValueError("The model has no storeys")
        storeys = [s for _, s in pairs]
        old = [s.Name for s in storeys]
        own = [str(n) for n in _split(names) if n not in (None, "")]
        if own:
            if len(own) != len(storeys):
                raise ValueError(f"{len(own)} names for {len(storeys)} storeys")
            new = [(name, None) for name in own]
        else:
            ground_index = min(
                range(len(pairs)), key=lambda i: abs(pairs[i][0] - float(ground or 0))
            )
            new = [storey_name(i - ground_index, scheme) for i in range(len(storeys))]
        for storey, (short, long) in zip(storeys, new, strict=True):
            attributes = {"Name": short}
            if long_names and long is not None:
                attributes["LongName"] = long
            ifcopenshell.api.attribute.edit_attributes(file, product=storey, attributes=attributes)
        return {
            "storeys": storeys,
            "old_names": old,
            "new_names": [short for short, _ in new],
            "file": file,
        }


_REFERENCES = ("auto", "bottom", "top", "placement")


def _element_height(element: ifcopenshell.entity_instance, reference: str, scale: float) -> float:
    """Height (metres) of an element by the chosen reference.

    "auto": slabs by their top (a floor slab belongs to the storey you stand on),
    everything else by its bottom. "bottom" / "top": lowest / highest point of
    the shape. "placement": the insertion point. Without a shape: the placement.
    """
    if reference == "auto":
        reference = "top" if element.is_a("IfcSlab") else "bottom"
    if reference in ("bottom", "top") and getattr(element, "Representation", None):
        settings = ifcopenshell.geom.settings()
        settings.set("use-world-coords", True)
        try:
            # Keep the shape in a variable: freeing it invalidates "geometry".
            shape = ifcopenshell.geom.create_shape(settings, element)
            heights = shape.geometry.verts[2::3]  # geometry is in metres
            if heights:
                return float(min(heights) if reference == "bottom" else max(heights))
        except RuntimeError:
            pass  # no usable shape: fall back to the placement
    if element.ObjectPlacement is not None:
        matrix = ifcopenshell.util.placement.get_local_placement(element.ObjectPlacement)
        return float(matrix[2, 3]) * scale
    raise ValueError(f"{element.is_a()} '{element.Name}' has no shape and no placement")


def _storey_of(
    container: ifcopenshell.entity_instance | None,
) -> ifcopenshell.entity_instance | None:
    """The storey of a container: the storey itself, or the storey a space belongs to."""
    while container is not None and not container.is_a("IfcBuildingStorey"):
        container = ifcopenshell.util.element.get_aggregate(container)
    return container


def _default_sort_targets(file: ifcopenshell.file) -> list[ifcopenshell.entity_instance]:
    """Elements that belong in a storey: not openings, not parts of another element."""
    found = []
    for element in file.by_type("IfcElement"):
        if element.is_a("IfcFeatureElement") or element.is_a("IfcVirtualElement"):
            continue
        if ifcopenshell.util.element.get_aggregate(element) is not None:
            continue  # parts follow their whole element
        if getattr(element, "ObjectPlacement", None) is not None:
            found.append(element)
    return found


@register_node
class SortIntoStoreys(Node):
    """Moves elements into the storey that matches their height."""

    type_id = "ifc.sort_into_storeys"
    label = "Sort into Storeys"
    category = "IFC / Structure"
    description = (
        "Puts every element into the storey it stands in, by height: the "
        "highest storey whose elevation is at or below the element. 'auto': slabs "
        "by their top (a floor belongs to the storey above it), everything else by "
        "the lowest point of its shape; or 'bottom', 'top', 'placement'. "
        "'tolerance' (m) lets e.g. a floor slab that starts a bit lower still "
        "count for the storey above. Empty 'elements' = all elements."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port(
            "elements", PortType.ELEMENT, "Empty: all elements", optional=True, access=Access.LIST
        ),
        Port("reference", PortType.STRING, default="auto", options=_REFERENCES),
        Port("tolerance", PortType.NUMBER, "metres", default=0.1),
    ]
    outputs = [
        Port("moved", PortType.ELEMENT, "Elements that changed their storey"),
        Port("storeys", PortType.ELEMENT, "The new storey of each moved element"),
        Port("count", PortType.NUMBER),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        elements: Any = None,
        reference: str = "auto",
        tolerance: float = 0.1,
    ) -> dict[str, Any]:
        if reference not in _REFERENCES:
            raise ValueError(f"Unknown reference '{reference}'")
        pairs = _sorted_storeys(file)
        if not pairs:
            raise ValueError("The model has no storeys")
        items = [e for e in _as_list(elements) if e is not None] or _default_sort_targets(file)
        scale = ifcopenshell.util.unit.calculate_unit_scale(file)
        tolerance = float(tolerance or 0)
        moves: dict[int, list[ifcopenshell.entity_instance]] = {}
        moved, targets = [], []
        for element in items:
            z = _element_height(element, reference, scale)
            target = pairs[0][1]
            for elevation, storey in pairs:
                if elevation <= z + tolerance:
                    target = storey
            if _storey_of(ifcopenshell.util.element.get_container(element)) == target:
                continue  # already there (also when it sits in a space of that storey)
            moves.setdefault(target.id(), []).append(element)
            moved.append(element)
            targets.append(target)
        for storey_id, products in moves.items():
            ifcopenshell.api.spatial.assign_container(
                file, products=products, relating_structure=file.by_id(storey_id)
            )
        return {"moved": moved, "storeys": targets, "count": len(moved), "file": file}
