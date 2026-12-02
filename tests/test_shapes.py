# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Shapes for the 3D view: fast kernel, openings already in the mesh, fallbacks."""

from __future__ import annotations

import itertools

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.unit
import numpy as np
import pytest

from ifcwizard import mesh, shapes
from ifcwizard.scene import HIDDEN_CLASSES, tessellate

# Wall 4 m long, 0.2 m thick, 3 m high; the opening is 1 x 1 m in its middle.
XS, YS, ZS = [0.0, 1.5, 2.5, 4.0], [0.0, 0.2], [0.0, 1.0, 2.0, 3.0]
HOLE_CELL = (1, 1)  # (x, z) cell of the opening
BOX_AREA = 2 * (4 * 3) + 2 * (4 * 0.2) + 2 * (3 * 0.2)  # 26.8 m²
CUT_AREA = BOX_AREA - 2 * 1 * 1 + 4 * 1 * 0.2  # 25.6 m²: two faces less, four reveals


def wall_mesh(with_hole: bool) -> tuple[list[tuple[float, ...]], list[list[int]]]:
    """A wall as quads on a 3 x 3 grid (so edges meet without T-junctions), outward faces."""
    filled = {(i, k) for i in range(3) for k in range(3)} - ({HOLE_CELL} if with_hole else set())
    verts: list[tuple[float, ...]] = []
    index: dict[tuple[float, ...], int] = {}

    def v(x: float, y: float, z: float) -> int:
        if (x, y, z) not in index:
            index[(x, y, z)] = len(verts)
            verts.append((x, y, z))
        return index[(x, y, z)]

    faces: list[list[int]] = []
    y0, y1 = YS
    for i, k in filled:
        x0, x1, z0, z1 = XS[i], XS[i + 1], ZS[k], ZS[k + 1]
        faces.append([v(x0, y0, z0), v(x1, y0, z0), v(x1, y0, z1), v(x0, y0, z1)])  # front (-y)
        faces.append([v(x0, y1, z0), v(x0, y1, z1), v(x1, y1, z1), v(x1, y1, z0)])  # back (+y)
        if (i - 1, k) not in filled:  # -x
            faces.append([v(x0, y0, z0), v(x0, y0, z1), v(x0, y1, z1), v(x0, y1, z0)])
        if (i + 1, k) not in filled:  # +x
            faces.append([v(x1, y0, z0), v(x1, y1, z0), v(x1, y1, z1), v(x1, y0, z1)])
        if (i, k - 1) not in filled:  # -z
            faces.append([v(x0, y0, z0), v(x0, y1, z0), v(x1, y1, z0), v(x1, y0, z0)])
        if (i, k + 1) not in filled:  # +z
            faces.append([v(x0, y0, z1), v(x1, y0, z1), v(x1, y1, z1), v(x0, y1, z1)])
    return verts, faces


def model_with_wall(
    precut: bool, opening: bool = True
) -> tuple[ifcopenshell.file, ifcopenshell.entity_instance]:
    """IFC4 model: a mesh wall (IfcPolygonalFaceSet), with an opening (extrusion)."""
    f = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="P")
    ifcopenshell.api.unit.assign_unit(f)
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    wall = ifcopenshell.api.root.create_entity(f, ifc_class="IfcWall", name="W")
    verts, faces = wall_mesh(with_hole=precut)
    rep = ifcopenshell.api.geometry.add_mesh_representation(
        f, context=body, vertices=[verts], faces=[faces]
    )
    for item in rep.Items:
        item.Closed = True
    ifcopenshell.api.geometry.assign_representation(f, product=wall, representation=rep)
    ifcopenshell.api.geometry.edit_object_placement(f, product=wall, matrix=np.eye(4))
    if not opening:
        return f, wall

    hole = ifcopenshell.api.root.create_entity(f, ifc_class="IfcOpeningElement", name="O")
    box = ifcopenshell.api.geometry.add_wall_representation(
        f, context=body, length=1.0, height=1.0, thickness=0.4
    )
    ifcopenshell.api.geometry.assign_representation(f, product=hole, representation=box)
    placement = np.eye(4)
    placement[:3, 3] = [1.5, -0.1, 1.0]  # through the wall, 10 cm beyond each face
    ifcopenshell.api.geometry.edit_object_placement(f, product=hole, matrix=placement)
    ifcopenshell.api.feature.add_feature(f, feature=hole, element=wall)
    return f, wall


def run(f: ifcopenshell.file) -> dict[int, tuple[str, float]]:
    """Kernel and surface area (m²) per element, as iter_shapes delivers them."""
    hidden = [e for cls in HIDDEN_CLASSES for e in f.by_type(cls)]
    result = {}
    for kernel, shape in shapes.iter_shapes(f, hidden, shapes.candidates(f, hidden)):
        verts, faces = shapes._arrays(shape)
        tri = verts[faces]
        area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        result[shape.id] = (kernel, float(area.sum() / 2))
    return result


def test_wall_mesh_is_closed():
    for with_hole in (True, False):
        verts, quads = wall_mesh(with_hole)
        triangles = [[q[0], q[i], q[i + 1]] for q in quads for i in (1, 2)]
        assert shapes.watertight(np.array(verts), np.array(triangles))


@pytest.mark.parametrize("precut", [True, False])
def test_wall_gets_its_opening_exactly_once(precut):
    """Already cut into the mesh: kept as it is. Not cut yet: cut (by any kernel)."""
    f, wall = model_with_wall(precut)
    kernel, area = run(f)[wall.id()]
    assert area == pytest.approx(CUT_AREA, abs=0.01)
    if precut:
        assert kernel in (shapes.FAST, shapes.UNCUT)  # no slow OpenCascade needed


def test_tessellate_reports_progress():
    f, _ = model_with_wall(precut=True)
    calls: list[tuple[int, int]] = []
    import ifcwizard.scene

    interval = ifcwizard.scene.PROGRESS_INTERVAL_S
    ifcwizard.scene.PROGRESS_INTERVAL_S = -1  # report after every element
    try:
        result = tessellate(f, progress=lambda done, total: calls.append((done, total)))
    finally:
        ifcwizard.scene.PROGRESS_INTERVAL_S = interval
    assert [e["ifc_class"] for e in result.elements] == ["IfcWall"]
    assert calls == [(1, 1)]


def test_opencascade_takes_over_when_the_fast_kernel_fails(monkeypatch):
    f, wall = model_with_wall(precut=False)
    monkeypatch.setattr(shapes, "FAST", "no-such-kernel")
    assert run(f)[wall.id()] == (shapes.EXACT, pytest.approx(CUT_AREA, abs=0.01))


def test_holes_from_a_wrong_triangulation_are_redone(monkeypatch):
    """A mesh the IFC file declares closed must come back closed, else OpenCascade redoes it."""
    f, wall = model_with_wall(precut=True, opening=False)
    assert run(f)[wall.id()][0] == shapes.FAST
    monkeypatch.setattr(shapes, "_cached_tight", lambda shape, cache: False)
    assert run(f)[wall.id()][0] == shapes.EXACT


def test_inside_and_watertight_on_a_box():
    box = mesh.box(0, 0, 0, 2, 1, 1)
    triangles = box.vertices[box.faces]
    points = np.array([[1.0, 0.5, 0.5], [3.0, 0.5, 0.5], [1.0, 0.5, 1.5], [0.1, 0.1, 0.9]])
    assert shapes.inside(points, triangles).tolist() == [True, False, False, True]
    assert shapes.watertight(box.vertices, box.faces)
    assert not shapes.watertight(box.vertices, box.faces[1:])  # one triangle missing


def test_inside_works_in_steps_for_big_meshes(monkeypatch):
    box = mesh.box(0, 0, 0, 1, 1, 1)
    points = np.array(list(itertools.product([0.25, 0.75, 1.5], repeat=3)))
    expected = shapes.inside(points, box.vertices[box.faces])
    monkeypatch.setattr(shapes, "MAX_PAIRS", 20)  # 12 triangles: one point per step
    assert shapes.inside(points, box.vertices[box.faces]).tolist() == expected.tolist()
    assert expected.sum() == 8  # the 2 x 2 x 2 points inside


def test_the_browser_uses_opencascade_only(monkeypatch):
    """CGAL can hang in WebAssembly: there everything goes through OpenCascade."""
    f, wall = model_with_wall(precut=False)
    monkeypatch.setattr(shapes, "FAST_USABLE", False)
    assert run(f)[wall.id()] == (shapes.EXACT, pytest.approx(CUT_AREA, abs=0.01))
