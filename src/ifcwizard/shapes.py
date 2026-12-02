# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The shapes of a model for the EXACT 3D view: IfcOpenShell, fast, with fallbacks.

In the browser the 3D view normally uses IFClite (see web.scene); this is the
IfcOpenShell way: the "Exact" view, the fallback, and native Python.

IfcOpenShell computes geometry with one of several kernels. Its default,
OpenCascade, is slow for triangle-mesh geometry (``IfcPolygonalFaceSet``,
``IfcTriangulatedFaceSet``), and big coordination models (e.g. exported from
Solibri, or IFC4 reference view) consist almost entirely of such meshes. CGAL
("cgal-simple") is about ten times faster there. Measured on a 132 MB IFC4
model with 6 800 elements: OpenCascade 69 s, this module 10 s (native Python).
In the browser CGAL can hang (see FAST_USABLE): there OpenCascade does all.

CGAL alone is not enough, so the shapes are computed in steps:

1. All elements that need no boolean operation, with CGAL. Its booleans are
   avoided: natively it fails silently when cutting openings into a mesh.
2. Elements with openings: many exports write the final shape (openings
   already cut) AND the opening objects; then the uncut shape is the right
   one. This is checked with the geometry (sample points inside each opening
   must be empty), not assumed.
3. Elements whose IFC mesh is declared closed but comes back with holes (a
   wrong triangulation), the rest of step 2, boolean shapes, and anything
   CGAL skipped or could not do at all: OpenCascade, only for these elements.

Shapes are in LOCAL coordinates with their placement matrix (see scene.py).
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Iterable, Iterator
from typing import Any

import ifcopenshell
import ifcopenshell.geom
import numpy as np

logger = logging.getLogger(__name__)

FAST = "cgal-simple"
EXACT = "opencascade"
# CGAL in IfcOpenShell's WebAssembly build (Pyodide, 0.8.5) hangs on some ordinary mesh
# elements (measured: an IfcWall of 5 IfcPolygonalFaceSet, 0.01 s natively, never ends
# in the browser). A hanging call can't be interrupted there, so the browser doesn't use it.
FAST_USABLE = sys.platform != "emscripten"
UNCUT = "cgal-simple-uncut"  # tag of shapes whose openings are already in the mesh

# Rays for the inside test; skewed so they don't run along edges of walls.
_RAYS = np.array([[0.5773, 0.5774, 0.5775], [-0.3123, 0.8341, -0.4547], [0.7071, -0.2913, 0.6442]])
_RAYS /= np.linalg.norm(_RAYS, axis=1, keepdims=True)


def candidates(file: ifcopenshell.file, hidden: Iterable[ifcopenshell.entity_instance]) -> set[int]:
    """Ids of the elements that may have a shape: products with a representation."""
    skip = {e.id() for e in hidden}
    return {p.id() for p in file.by_type("IfcProduct") if p.Representation and p.id() not in skip}


def iter_shapes(
    file: ifcopenshell.file,
    hidden: list[ifcopenshell.entity_instance],
    wanted: set[int],
) -> Iterator[tuple[str, Any]]:
    """Yield ``(kernel, shape)`` once for each element that has geometry.

    ``hidden``: elements not to compute (e.g. spaces); ``wanted``: the ids of
    :func:`candidates`, to know which elements are still missing at the end.
    """
    if not FAST_USABLE:  # browser: CGAL can hang there, OpenCascade for everything
        for shape in _iterate(file, EXACT, exclude=hidden):
            if len(shape.geometry.faces):
                yield EXACT, shape
        return

    done: set[int] = set()
    retry: set[int] = set()  # elements for the next steps
    broken: set[int] = set()  # wrong triangulation: straight to OpenCascade
    closed_cache: dict[int, bool] = {}
    tight_cache: dict[str, bool] = {}
    # CGAL never cuts: in the browser (WebAssembly) its booleans can take many minutes per
    # element, and natively it fails silently on meshes. Elements with openings or boolean
    # shapes skip step 1.
    cutting = [file.by_id(i) for i in sorted(wanted) if _needs_cutting(file.by_id(i))]
    retry.update(e.id() for e in cutting)

    # 1. everything else with CGAL
    try:
        for shape in _iterate(file, FAST, exclude=hidden + cutting):
            if not len(shape.geometry.faces):
                retry.add(shape.id)  # e.g. openings it could not cut
                continue
            if _declared_closed(file.by_id(shape.id), closed_cache) and not _cached_tight(
                shape, tight_cache
            ):
                broken.add(shape.id)  # a wrong triangulation left holes
                continue
            done.add(shape.id)
            yield FAST, shape
    except Exception:  # e.g. an IfcOpenShell build without CGAL: OpenCascade does the rest
        logger.warning("Fast geometry kernel failed, using OpenCascade", exc_info=True)

    missing = (wanted | retry | broken) - done
    if not missing:
        return

    # 2. openings already cut into the mesh: the uncut shape is the right one
    with_openings = [
        e
        for e in map(file.by_id, sorted(missing - broken))
        if _openings(e) and not _has_booleans(e)
    ]
    if with_openings:
        try:
            for kernel, shape in _uncut_shapes(file, with_openings):
                done.add(shape.id)
                yield kernel, shape
        except Exception:
            logger.warning("Checking openings failed, using OpenCascade", exc_info=True)

    # 3. the rest with OpenCascade (exact, slow, only these elements)
    rest = [file.by_id(i) for i in sorted(missing - done)]
    if rest:
        logger.info("OpenCascade for %d of %d elements", len(rest), len(wanted))
        for shape in _iterate(file, EXACT, include=rest):
            if len(shape.geometry.faces) and shape.id not in done:
                done.add(shape.id)
                yield EXACT, shape


def _iterate(
    file: ifcopenshell.file,
    kernel: str,
    include: list[ifcopenshell.entity_instance] | None = None,
    exclude: list[ifcopenshell.entity_instance] | None = None,
    cut_openings: bool = True,
) -> Iterator[Any]:
    """The shapes of an IfcOpenShell iterator, in local coordinates."""
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", False)
    settings.set("weld-vertices", False)  # keep hard edges sharp (own normals per face)
    if not cut_openings:
        settings.set("disable-opening-subtractions", True)
    if include is not None and not include:
        return
    iterator = ifcopenshell.geom.iterator(
        settings, file, 1, include=include, exclude=exclude or None, geometry_library=kernel
    )
    if not iterator.initialize():
        return
    while True:
        yield iterator.get()
        if not iterator.next():
            break


# --- Openings that are already in the mesh ---------------------------------------------------


def _openings(element: ifcopenshell.entity_instance) -> list[ifcopenshell.entity_instance]:
    return [rel.RelatedOpeningElement for rel in getattr(element, "HasOpenings", None) or []]


def _needs_cutting(element: ifcopenshell.entity_instance) -> bool:
    """True if computing the element's shape means a boolean operation."""
    return bool(_openings(element)) or _has_booleans(element)


def _has_booleans(element: ifcopenshell.entity_instance) -> bool:
    """True if the element's body contains a boolean shape (e.g. a wall clipped by a roof)."""
    stack = [item for rep in element.Representation.Representations for item in rep.Items]
    while stack:
        item = stack.pop()
        if item.is_a("IfcBooleanResult"):  # also IfcBooleanClippingResult
            return True
        if item.is_a("IfcMappedItem"):
            stack.extend(item.MappingSource.MappedRepresentation.Items)
    return False


def _uncut_shapes(
    file: ifcopenshell.file, elements: list[ifcopenshell.entity_instance]
) -> Iterator[tuple[str, Any]]:
    """Shapes without cutting the openings, for elements whose mesh already has the holes."""
    holes: dict[int, np.ndarray | None] = {}  # opening id -> triangles (world), None: not closed
    openings = [o for e in elements for o in _openings(e)]
    for shape in _iterate(file, FAST, include=openings):
        verts, faces = _arrays(shape)
        if len(faces):
            holes[shape.id] = _to_world(shape, verts)[faces] if watertight(verts, faces) else None
    for shape in _iterate(file, FAST, include=elements, cut_openings=False):
        element = file.by_id(shape.id)
        if _already_cut(shape, [holes.get(o.id()) for o in _openings(element)]):
            yield UNCUT, shape


# Sample points in a box (4 x 4 x 4, away from its faces), as fractions of its size.
_SAMPLES = (np.stack(np.meshgrid(*[np.arange(4)] * 3, indexing="ij"), -1).reshape(-1, 3) + 0.5) / 4
CUT_TOLERANCE = 0.1  # share of the opening that may still be solid (points on its border)
MAX_PAIRS = 500_000  # points x triangles per step of the inside test (memory: ~100 MB)


def _already_cut(shape: Any, holes: list[np.ndarray | None]) -> bool:
    """True if every opening of the element is already a hole in its (uncut) mesh.

    Sample points: inside the opening's shape AND inside the element's box,
    in the element's own coordinates (there a wall runs along its axes). If
    the mesh is solid there, the opening still has to be cut. An opening
    that only touches the element has no such points: nothing to cut. Unsure
    (a mesh that isn't closed, an opening without geometry) counts as "not
    cut", so OpenCascade cuts it.
    """
    verts, faces = _arrays(shape)
    if not len(faces) or any(h is None for h in holes) or not watertight(verts, faces):
        return False
    to_local = np.linalg.inv(_matrix(shape))
    low, high = verts.min(axis=0), verts.max(axis=0)
    triangles = verts[faces]
    for hole in holes:
        assert hole is not None
        local = hole @ to_local[:3, :3].T + to_local[:3, 3]  # (m, 3, 3) triangles
        corners = local.reshape(-1, 3)
        start = np.maximum(corners.min(axis=0), low)
        end = np.minimum(corners.max(axis=0), high)
        if (start >= end).any():
            continue  # the opening doesn't reach into the element: nothing to cut
        points = start + _SAMPLES * (end - start)
        points = points[inside(points, local)]
        if len(points) and inside(points, triangles).mean() > CUT_TOLERANCE:
            return False
    return True


def inside(points: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    """Which points (k, 3) are inside a closed triangle mesh (m, 3, 3)?

    Rays in 3 skewed directions count the crossings (odd = inside); the
    majority decides, so a ray that grazes an edge doesn't spoil the result.
    """
    points = np.atleast_2d(points)
    step = max(1, MAX_PAIRS // max(len(triangles), 1))  # bounded memory for big meshes
    if len(points) > step:
        chunks = [inside(points[i : i + step], triangles) for i in range(0, len(points), step)]
        return np.concatenate(chunks)
    v0 = triangles[:, 0]
    e1, e2 = triangles[:, 1] - v0, triangles[:, 2] - v0
    s = points[:, None, :] - v0[None, :, :]  # (k, m, 3)
    q = np.cross(s, e1[None, :, :])
    votes = np.zeros(len(points), dtype=int)
    for ray in _RAYS:  # Möller-Trumbore, all points x all triangles at once
        h = np.cross(ray, e2)
        a = np.einsum("ij,ij->i", e1, h)
        usable = np.abs(a) > 1e-12
        inv = np.divide(1.0, a, out=np.zeros_like(a), where=usable)
        u = inv * np.einsum("kij,ij->ki", s, h)
        v = inv * (q @ ray)
        t = inv * np.einsum("ij,kij->ki", e2, q)
        hits = usable & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-9)
        votes += hits.sum(axis=1) % 2
    return votes >= 2


# --- Holes from a wrong triangulation --------------------------------------------------------


def _declared_closed(element: ifcopenshell.entity_instance, cache: dict[int, bool]) -> bool:
    """True if the element's body consists only of meshes the IFC file marks as closed."""
    found = False
    stack = [
        item
        for rep in element.Representation.Representations
        if rep.RepresentationIdentifier == "Body"
        for item in rep.Items
    ]
    while stack:
        item = stack.pop()
        if item.is_a("IfcMappedItem"):
            stack.extend(item.MappingSource.MappedRepresentation.Items)
            continue
        key = item.id()
        if key not in cache:
            closed = getattr(item, "Closed", None) is True
            cache[key] = closed and item.is_a("IfcTessellatedFaceSet")
        if not cache[key]:
            return False
        found = True
    return found


def _cached_tight(shape: Any, cache: dict[str, bool]) -> bool:
    key = str(shape.geometry.id)  # elements of one type share their shape
    if key not in cache:
        cache[key] = watertight(*_arrays(shape))
    return cache[key]


def watertight(verts: np.ndarray, faces: np.ndarray, grid: float = 1e-5) -> bool:
    """True if every edge of the mesh is shared by an even number of triangles.

    Corners closer than ``grid`` (metres) count as one; this also joins the
    corners that IfcOpenShell repeats per face (weld-vertices off).
    """
    if not len(faces):
        return False
    _, welded = np.unique(np.round(verts / grid).astype(np.int64), axis=0, return_inverse=True)
    corners = welded.reshape(-1)[faces]
    edges = np.concatenate([corners[:, [0, 1]], corners[:, [1, 2]], corners[:, [2, 0]]])
    edges = np.sort(edges[edges[:, 0] != edges[:, 1]], axis=1)
    keys = edges[:, 0] * (int(corners.max()) + 1) + edges[:, 1]
    _, counts = np.unique(keys, return_counts=True)
    return not (counts % 2).any()


# --- Placement ---------------------------------------------------------------------------------


def _arrays(shape: Any) -> tuple[np.ndarray, np.ndarray]:
    """Corners (n, 3) and triangles (m, 3) of a shape, in its local coordinates."""
    geometry = shape.geometry
    verts = np.asarray(geometry.verts, dtype=float).reshape(-1, 3)
    return verts, np.asarray(geometry.faces, dtype=np.int64).reshape(-1, 3)


def _matrix(shape: Any) -> np.ndarray:
    """4 x 4 placement in metres (IfcOpenShell gives it column by column)."""
    return np.array(shape.transformation.matrix, dtype=np.float64).reshape(4, 4).T


def _to_world(shape: Any, verts: np.ndarray) -> np.ndarray:
    matrix = _matrix(shape)
    return verts @ matrix[:3, :3].T + matrix[:3, 3]


__all__ = ["EXACT", "FAST", "UNCUT", "candidates", "inside", "iter_shapes", "watertight"]
