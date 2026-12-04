# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""A sample of a model: only the elements in a box, as a small IFC file.

Building and testing nodes on a big model is slow (ZEGA: 132 MB, 17 s to open
in the browser after every change). On a sample of a few hundred elements the
same nodes run in seconds; when they work, the whole model is one click away
(see "Sample" in the editor's toolbar). The editor picks the elements in the
box from the 3D view's triangles (frontend/src/engine/ifclite.ts).

The sample keeps what the nodes read: properties, quantities, types,
materials, classifications, the storeys and building, openings (they shape
walls and their quantities), the parts of an assembly and groups. A
relationship to an element outside the box is left out, or keeps only its
members inside. ifcpatch's ExtractElements does the same for a query, but
checks every asset for duplicates: 86 s instead of 3 s for 2 300 elements.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import ifcopenshell

Entity = ifcopenshell.entity_instance


def extract(file: ifcopenshell.file, ids: Iterable[int]) -> ifcopenshell.file:
    """A new model with the elements ``ids`` (express ids) and what belongs to them."""
    keep = _kept(file, ids)
    products = {p.id() for p in file.by_type("IfcProduct")}
    new = ifcopenshell.file(schema_version=file.schema_version)
    for project in file.by_type("IfcProject"):
        new.add(project)  # units and representation contexts
    for element_id in sorted(keep):
        new.add(file.by_id(element_id))

    def copied(value: Any) -> Any:
        if isinstance(value, ifcopenshell.entity_instance):
            return new.add(value)
        if isinstance(value, tuple):
            return tuple(copied(v) for v in value)
        return value

    for rel in file.by_type("IfcRelationship"):
        values = _inside(rel, keep, products)
        if values is not None:
            new.create_entity(rel.is_a(), *[copied(v) for v in values])
    return new


def _kept(file: ifcopenshell.file, ids: Iterable[int]) -> set[int]:
    """The elements, their openings and assembly (all of it), and the spatial structure."""
    keep: set[int] = set()
    todo = [file.by_id(i) for i in ids]
    while todo:
        element = todo.pop()
        if element.id() in keep:
            continue
        keep.add(element.id())
        if _is_structure(element):
            continue  # a storey would bring all its rooms
        todo += [rel.RelatedOpeningElement for rel in getattr(element, "HasOpenings", ())]
        for rel in getattr(element, "IsDecomposedBy", ()):
            todo += rel.RelatedObjects
        todo += [rel.RelatingObject for rel in getattr(element, "Decomposes", ())]
    # rooms only in the box; site, building and storeys always (elements are placed in them)
    keep |= {s.id() for s in file.by_type("IfcSpatialStructureElement") if _is_structure(s)}
    return keep


def _is_structure(element: ifcopenshell.entity_instance) -> bool:
    return element.is_a("IfcSpatialStructureElement") and not element.is_a("IfcSpace")


def _inside(rel: ifcopenshell.entity_instance, keep: set[int], products: set[int]) -> list | None:
    """The relationship's values with only the kept elements (None: it isn't about them)."""
    values = []
    for value in rel:
        if isinstance(value, ifcopenshell.entity_instance):
            if value.id() in products and value.id() not in keep:
                return None
        elif value and isinstance(value, tuple) and isinstance(value[0], Entity):
            value = tuple(v for v in value if v.id() not in products or v.id() in keep)
            if not value:
                return None
        values.append(value)
    return values
