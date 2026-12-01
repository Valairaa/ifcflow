# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Geometry as simple triangle meshes, and booleans (union / difference).

A :class:`Mesh` is what flows along a green-blue "geometry" wire:

* ``vertices``: corner points in **metres, world coordinates** (n x 3),
* ``faces``: triangles as three vertex indices each (m x 3).

World coordinates make it easy to combine elements from different places in
the model and to turn the result back into a new IFC element.

Booleans use IfcOpenShell's own geometry kernel, so they also work in the
browser (Pyodide has no other mesh library): both shapes are written as
IFC solids into a small scratch model, combined with an ``IfcBooleanResult``,
and IfcOpenShell computes the resulting triangles.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import ifcopenshell
import ifcopenshell.geom
import numpy as np

Operation = Literal["union", "difference", "intersection"]


@dataclass(eq=False)  # compare by identity: two meshes are never "equal"
class Mesh:
    """A closed triangle mesh in metres (world coordinates)."""

    vertices: np.ndarray  # shape (n, 3), float
    faces: np.ndarray  # shape (m, 3), int
    color: str | None = None  # "#rrggbb" in the 3D view (set by the Color node)

    def __post_init__(self) -> None:
        self.vertices = np.asarray(self.vertices, dtype=float).reshape(-1, 3)
        self.faces = np.asarray(self.faces, dtype=int).reshape(-1, 3)

    @property
    def volume(self) -> float:
        """Volume in m³ (only meaningful for closed meshes)."""
        tri = self.vertices[self.faces]
        signed = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6
        return abs(float(signed))

    @property
    def area(self) -> float:
        """Surface area in m²."""
        tri = self.vertices[self.faces]
        return float(
            np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1).sum() / 2
        )

    @property
    def minimum(self) -> list[float]:
        return self.vertices.min(axis=0).tolist() if len(self.vertices) else [0.0] * 3

    @property
    def maximum(self) -> list[float]:
        return self.vertices.max(axis=0).tolist() if len(self.vertices) else [0.0] * 3

    @property
    def center(self) -> list[float]:
        """Centre of the bounding box."""
        return ((np.array(self.minimum) + np.array(self.maximum)) / 2).tolist()

    def moved(self, dx: float, dy: float, dz: float) -> Mesh:
        """A copy shifted by (dx, dy, dz) metres."""
        return Mesh(self.vertices + np.array([dx, dy, dz], dtype=float), self.faces.copy())

    def summary(self) -> dict[str, object]:
        """Short description for the editor (the full mesh is not sent)."""
        return {
            "kind": "geometry",
            "vertices": len(self.vertices),
            "triangles": len(self.faces),
            "volume": round(self.volume, 6),
        }


# --- Creating meshes ----------------------------------------------------------

# The 12 triangles of a box, counter-clockwise seen from outside.
_BOX_FACES = [
    [0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
    [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7],
]  # fmt: skip


def box(x: float, y: float, z: float, length: float, width: float, height: float) -> Mesh:
    """A box with its lower corner at (x, y, z), sizes in metres along X, Y, Z."""
    if min(length, width, height) <= 0:
        raise ValueError("Length, width and height must be greater than 0")
    x1, y1, z1 = x + length, y + width, z + height
    corners = [
        [x, y, z], [x1, y, z], [x1, y1, z], [x, y1, z],
        [x, y, z1], [x1, y, z1], [x1, y1, z1], [x, y1, z1],
    ]  # fmt: skip
    return Mesh(np.array(corners), np.array(_BOX_FACES))


def _world_settings() -> ifcopenshell.geom.settings:
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)  # place every element where it is in the model
    return settings


def element_mesh(element: ifcopenshell.entity_instance) -> Mesh | None:
    """The geometry of an IFC element (openings already cut), or None if it has none."""
    if not getattr(element, "Representation", None):
        return None
    try:
        shape = ifcopenshell.geom.create_shape(_world_settings(), element)
    except RuntimeError as exc:
        raise ValueError(f"No geometry for {element.is_a()} '{element.Name}': {exc}") from exc
    mesh = Mesh(np.array(shape.geometry.verts), np.array(shape.geometry.faces))
    return mesh if len(mesh.faces) else None


# --- Booleans -----------------------------------------------------------------


def _as_solid(scratch: ifcopenshell.file, mesh: Mesh) -> ifcopenshell.entity_instance:
    """Write a mesh as IfcFacetedBrep (a solid that every IFC schema knows)."""
    points = [scratch.createIfcCartesianPoint([float(c) for c in p]) for p in mesh.vertices]
    faces = [
        scratch.createIfcFace(
            [
                scratch.createIfcFaceOuterBound(
                    scratch.createIfcPolyLoop([points[i] for i in t]), True
                )
            ]
        )
        for t in mesh.faces
    ]
    return scratch.createIfcFacetedBrep(scratch.createIfcClosedShell(faces))


def boolean(a: list[Mesh], b: list[Mesh], operation: Operation) -> Mesh | None:
    """Combine meshes.

    * ``union``: everything in A and B melted into one shape,
    * ``difference``: A (all of A melted together) minus everything in B,
    * ``intersection``: only the part where A and B overlap.

    Returns None if the result is empty (e.g. no overlap).
    """
    if not a:
        raise ValueError("Group A is empty")
    if operation not in ("union", "difference", "intersection"):
        raise ValueError(f"Unknown operation '{operation}'")
    scratch = ifcopenshell.file(schema="IFC4")  # throw-away model, metres

    def chain(op: str, first: ifcopenshell.entity_instance, others: list[Mesh]):
        result = first
        for mesh in others:
            result = scratch.createIfcBooleanResult(op, result, _as_solid(scratch, mesh))
        return result

    if operation == "union":
        item = chain("UNION", _as_solid(scratch, a[0]), a[1:] + b)
    else:
        group_a = chain("UNION", _as_solid(scratch, a[0]), a[1:])
        if not b:
            item = group_a
        elif operation == "difference":
            item = chain("DIFFERENCE", group_a, b)
        else:
            item = scratch.createIfcBooleanResult(
                "INTERSECTION", group_a, chain("UNION", _as_solid(scratch, b[0]), b[1:])
            )
    shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), item)
    mesh = Mesh(np.array(shape.verts), np.array(shape.faces))
    return mesh if len(mesh.faces) else None
