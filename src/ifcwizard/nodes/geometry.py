# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Geometry nodes: take shapes out of IFC, combine them, measure them.

Typical use (melt two walls into one)::

    Select "IfcWall" ─> Element Geometry ─> Boolean (union) ─> Create Element ─> Save IFC

All geometry is in metres and world coordinates (see ifcwizard/mesh.py).
"""

from __future__ import annotations

from typing import Any

import ifcopenshell

from ifcwizard import mesh as meshes
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.mesh import Mesh
from ifcwizard.vector import Vector, as_vector


def _flat_meshes(value: Any) -> list[Mesh]:
    """All meshes in a (nested) list; empty entries (None) are skipped."""
    if value is None:
        return []
    if isinstance(value, Mesh):
        return [value]
    if isinstance(value, list | tuple):
        return [m for item in value for m in _flat_meshes(item)]
    raise TypeError(f"Expected geometry, got {type(value).__name__}")


@register_node
class ElementGeometry(Node):
    type_id = "geom.from_element"
    label = "Element Geometry"
    category = "Geometry"
    description = (
        "The 3D shape of an element (with openings cut out), in metres. "
        "Elements without a shape give an empty value."
    )
    inputs = [Port("element", PortType.ELEMENT)]
    outputs = [Port("geometry", PortType.GEOMETRY), Port("volume", PortType.NUMBER)]

    def run(self, element: ifcopenshell.entity_instance) -> dict[str, Any]:
        shape = meshes.element_mesh(element)
        return {"geometry": shape, "volume": shape.volume if shape else None}


@register_node
class Box(Node):
    type_id = "geom.box"
    label = "Box"
    category = "Geometry"
    description = "A box from its lower corner (x, y, z) and its size, in metres."
    inputs = [
        Port("x", PortType.NUMBER, default=0.0),
        Port("y", PortType.NUMBER, default=0.0),
        Port("z", PortType.NUMBER, default=0.0),
        Port("length", PortType.NUMBER, default=1.0, description="along X"),
        Port("width", PortType.NUMBER, default=1.0, description="along Y"),
        Port("height", PortType.NUMBER, default=1.0, description="along Z"),
    ]
    outputs = [Port("geometry", PortType.GEOMETRY)]

    def run(
        self, x: float, y: float, z: float, length: float, width: float, height: float
    ) -> dict[str, Any]:
        return {"geometry": meshes.box(x, y, z, length, width, height)}


@register_node
class Boolean(Node):
    type_id = "geom.boolean"
    label = "Boolean"
    category = "Geometry"
    description = (
        "union: melt A and B into one shape. difference: A minus B (e.g. cut a "
        "recess). intersection: only the overlap. Connect several shapes to A "
        "or B; they are melted together first."
    )
    inputs = [
        Port("a", PortType.GEOMETRY, access=Access.LIST),
        Port("b", PortType.GEOMETRY, access=Access.LIST, optional=True),
        Port(
            "operation",
            PortType.STRING,
            default="union",
            options=("union", "difference", "intersection"),
        ),
    ]
    outputs = [Port("geometry", PortType.GEOMETRY), Port("volume", PortType.NUMBER)]

    def run(self, a: Any, b: Any, operation: str) -> dict[str, Any]:
        result = meshes.boolean(_flat_meshes(a), _flat_meshes(b), operation)  # type: ignore[arg-type]
        return {"geometry": result, "volume": result.volume if result else 0.0}


@register_node
class Move(Node):
    type_id = "geom.move"
    label = "Move"
    category = "Geometry"
    description = "Shifts a shape by dx, dy, dz metres, plus an optional vector."
    inputs = [
        Port("geometry", PortType.GEOMETRY),
        Port("dx", PortType.NUMBER, default=0.0),
        Port("dy", PortType.NUMBER, default=0.0),
        Port("dz", PortType.NUMBER, default=0.0),
        Port(
            "vector", PortType.VECTOR, "Move along this vector (added to dx, dy, dz)", optional=True
        ),
    ]
    outputs = [Port("geometry", PortType.GEOMETRY)]

    def run(
        self, geometry: Mesh, dx: float, dy: float, dz: float, vector: Any = None
    ) -> dict[str, Any]:
        offset = as_vector(vector) if vector is not None else Vector(0, 0, 0)
        return {"geometry": geometry.moved(dx + offset.x, dy + offset.y, dz + offset.z)}


@register_node
class GeometryInfo(Node):
    type_id = "geom.info"
    label = "Geometry Info"
    category = "Geometry"
    description = "Volume (m³), surface (m²), bounding box and centre (m) of a shape."
    inputs = [Port("geometry", PortType.GEOMETRY)]
    outputs = [
        Port("volume", PortType.NUMBER),
        Port("area", PortType.NUMBER),
        Port("minimum", PortType.VECTOR, description="Lowest corner (x, y, z)"),
        Port("maximum", PortType.VECTOR, description="Highest corner (x, y, z)"),
        Port("center", PortType.VECTOR, description="Centre of the bounding box (x, y, z)"),
    ]

    def run(self, geometry: Mesh) -> dict[str, Any]:
        return {
            "volume": geometry.volume,
            "area": geometry.area,
            "minimum": Vector.of(geometry.minimum),
            "maximum": Vector.of(geometry.maximum),
            "center": Vector.of(geometry.center),
        }
