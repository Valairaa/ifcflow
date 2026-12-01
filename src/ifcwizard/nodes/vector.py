# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Vector nodes: build, take apart and calculate with directions and points.

Like the vector components in Grasshopper. Everything is in metres. A vector
input can come from a wire or be typed as "x, y, z" (e.g. "0, 0, 1").

Typical uses::

    Element Geometry ─> Surface Normals ─> Vector Angle (to 0,0,1) ─> Compare < 5°
        -> faces that point up (e.g. roofs, floors)

    Element Axes ─ origin ─> Distance <─ origin ─ Element Axes
        -> distance between two elements
"""

from __future__ import annotations

from typing import Any

import ifcopenshell
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import numpy as np

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import PortType
from ifcwizard.mesh import Mesh
from ifcwizard.vector import Vector, as_vector

CATEGORY = "Vector"
UP = "0, 0, 1"


def _vector_port(name: str, default: str = "0, 0, 0", description: str = "") -> Port:
    # Typed defaults are text: a list [0, 0, 1] would be split into 3 items.
    return Port(name, PortType.VECTOR, description or "x, y, z", default=default)


@register_node
class ConstructVector(Node):
    type_id = "vec.vector"
    label = "Vector XYZ"
    category = CATEGORY
    description = "Makes a vector (or point) from x, y and z in metres."
    inputs = [
        Port("x", PortType.NUMBER, default=0.0),
        Port("y", PortType.NUMBER, default=0.0),
        Port("z", PortType.NUMBER, default=1.0),
    ]
    outputs = [Port("vector", PortType.VECTOR), Port("length", PortType.NUMBER)]

    def run(self, x: float, y: float, z: float) -> dict[str, Any]:
        vector = Vector.of((x or 0, y or 0, z or 0))
        return {"vector": vector, "length": vector.length}


@register_node
class DeconstructVector(Node):
    type_id = "vec.deconstruct"
    label = "Deconstruct Vector"
    category = CATEGORY
    description = "Splits a vector into x, y, z and gives its length."
    inputs = [_vector_port("vector", UP)]
    outputs = [
        Port("x", PortType.NUMBER),
        Port("y", PortType.NUMBER),
        Port("z", PortType.NUMBER),
        Port("length", PortType.NUMBER),
    ]

    def run(self, vector: Any) -> dict[str, Any]:
        v = as_vector(vector)
        return {"x": v.x, "y": v.y, "z": v.z, "length": v.length}


_OPERATIONS = ("a + b", "a - b", "a × b (cross)")


@register_node
class VectorMath(Node):
    type_id = "vec.math"
    label = "Vector Math"
    category = CATEGORY
    description = (
        "Adds or subtracts two vectors, or gives the cross product (a vector "
        "standing at right angles on both, e.g. a wall's normal from two edges)."
    )
    inputs = [
        _vector_port("a", "1, 0, 0"),
        Port("operation", PortType.STRING, default=_OPERATIONS[0], options=_OPERATIONS),
        _vector_port("b", "0, 1, 0"),
    ]
    outputs = [Port("vector", PortType.VECTOR), Port("length", PortType.NUMBER)]

    def run(self, a: Any, operation: str, b: Any) -> dict[str, Any]:
        va, vb = as_vector(a), as_vector(b)
        if operation == _OPERATIONS[0]:
            result = va + vb
        elif operation == _OPERATIONS[1]:
            result = va - vb
        elif operation == _OPERATIONS[2]:
            result = va.cross(vb)
        else:
            raise ValueError(f"Unknown operation '{operation}'")
        return {"vector": result, "length": result.length}


@register_node
class DotProduct(Node):
    type_id = "vec.dot"
    label = "Dot Product"
    category = CATEGORY
    description = (
        "a · b. With unit vectors: 1 = same direction, 0 = at right angles, -1 = opposite."
    )
    inputs = [_vector_port("a", UP), _vector_port("b", UP)]
    outputs = [Port("result", PortType.NUMBER)]

    def run(self, a: Any, b: Any) -> dict[str, Any]:
        return {"result": as_vector(a).dot(b)}


@register_node
class ScaleVector(Node):
    type_id = "vec.scale"
    label = "Scale Vector"
    category = CATEGORY
    description = "Multiplies a vector by a factor (-1 turns it around)."
    inputs = [_vector_port("vector", UP), Port("factor", PortType.NUMBER, default=1.0)]
    outputs = [Port("vector", PortType.VECTOR)]

    def run(self, vector: Any, factor: float) -> dict[str, Any]:
        return {"vector": as_vector(vector).scaled(factor)}


@register_node
class UnitVector(Node):
    type_id = "vec.unit"
    label = "Unit Vector"
    category = CATEGORY
    description = "The same direction with length 1 (normalised)."
    inputs = [_vector_port("vector", UP)]
    outputs = [Port("vector", PortType.VECTOR)]

    def run(self, vector: Any) -> dict[str, Any]:
        return {"vector": as_vector(vector).unit()}


@register_node
class VectorAngle(Node):
    type_id = "vec.angle"
    label = "Vector Angle"
    category = CATEGORY
    description = "Angle between two directions in degrees (0 to 180)."
    inputs = [_vector_port("a", UP), _vector_port("b", UP)]
    outputs = [Port("degrees", PortType.NUMBER)]

    def run(self, a: Any, b: Any) -> dict[str, Any]:
        return {"degrees": as_vector(a).angle(b)}


@register_node
class RotateVector(Node):
    type_id = "vec.rotate"
    label = "Rotate Vector"
    category = CATEGORY
    description = "Turns a vector around an axis by an angle (degrees, anticlockwise)."
    inputs = [
        _vector_port("vector", "1, 0, 0"),
        _vector_port("axis", UP, "Axis to turn around (default: up)"),
        Port("degrees", PortType.NUMBER, default=90.0),
    ]
    outputs = [Port("vector", PortType.VECTOR)]

    def run(self, vector: Any, axis: Any, degrees: float) -> dict[str, Any]:
        return {"vector": as_vector(vector).rotated(axis, degrees)}


@register_node
class Distance(Node):
    type_id = "vec.distance"
    label = "Distance"
    category = CATEGORY
    description = "Distance between two points in metres."
    inputs = [_vector_port("a"), _vector_port("b", "1, 0, 0")]
    outputs = [Port("distance", PortType.NUMBER), Port("vector", PortType.VECTOR)]

    def run(self, a: Any, b: Any) -> dict[str, Any]:
        difference = as_vector(b) - as_vector(a)
        return {"distance": difference.length, "vector": difference}


@register_node
class SurfaceNormals(Node):
    type_id = "vec.normals"
    label = "Surface Normals"
    category = CATEGORY
    description = (
        "The directions the faces of a shape point to (outwards, length 1), with "
        "their area (m²) and centre. 'Merge' combines faces with the same "
        "direction, so a box gives 6 normals."
    )
    inputs = [
        Port("geometry", PortType.GEOMETRY),
        Port("merge", PortType.BOOLEAN, "One entry per direction", default=True),
    ]
    outputs = [
        Port("normals", PortType.VECTOR),
        Port("areas", PortType.NUMBER),
        Port("centers", PortType.VECTOR),
    ]

    def run(self, geometry: Mesh, merge: bool) -> dict[str, Any]:
        triangles = geometry.vertices[geometry.faces]  # (m, 3, 3)
        cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        doubled = np.linalg.norm(cross, axis=1)
        keep = doubled > 1e-12  # skip degenerate triangles
        normals = cross[keep] / doubled[keep, None]
        areas = doubled[keep] / 2
        centers = triangles[keep].mean(axis=1)
        if not merge:
            return {
                "normals": [Vector.of(n).rounded() for n in normals],
                "areas": areas.tolist(),
                "centers": [Vector.of(c) for c in centers],
            }
        groups: dict[tuple[float, ...], list[int]] = {}
        for index, normal in enumerate(np.round(normals, 4)):
            groups.setdefault(tuple(normal + 0.0), []).append(index)
        result: dict[str, list[Any]] = {"normals": [], "areas": [], "centers": []}
        for members in groups.values():
            weights = areas[members]
            direction = (normals[members] * weights[:, None]).sum(axis=0)
            result["normals"].append(Vector.of(direction / np.linalg.norm(direction)).rounded())
            result["areas"].append(float(weights.sum()))
            result["centers"].append(
                Vector.of((centers[members] * weights[:, None]).sum(axis=0) / weights.sum())
            )
        return result


@register_node
class ElementAxes(Node):
    type_id = "vec.element_axes"
    label = "Element Axes"
    category = CATEGORY
    description = (
        "Where an element sits and how it is turned: its origin (point, metres) "
        "and its local x / y / z directions (e.g. along a wall and across it)."
    )
    inputs = [Port("element", PortType.ELEMENT)]
    outputs = [
        Port("origin", PortType.VECTOR),
        Port("x_axis", PortType.VECTOR),
        Port("y_axis", PortType.VECTOR),
        Port("z_axis", PortType.VECTOR),
    ]

    def run(self, element: ifcopenshell.entity_instance) -> dict[str, Any]:
        placement = getattr(element, "ObjectPlacement", None)
        if placement is None:
            raise ValueError(f"{element.is_a()} '{element.Name}' has no placement")
        matrix = ifcopenshell.util.placement.get_local_placement(placement)
        scale = ifcopenshell.util.unit.calculate_unit_scale(element.file)
        return {
            "origin": Vector.of(matrix[:3, 3] * scale),
            "x_axis": Vector.of(matrix[:3, 0]).rounded(),
            "y_axis": Vector.of(matrix[:3, 1]).rounded(),
            "z_axis": Vector.of(matrix[:3, 2]).rounded(),
        }
