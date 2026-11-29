# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""Geometry, booleans and the Create / Deconstruct Element nodes."""

from __future__ import annotations

from pathlib import Path

import ifcopenshell
import pytest

from ifcflow import mesh
from ifcflow.nodes.elements import CreateElement, DeconstructElement, iter_properties
from ifcflow.serialize import to_json

SAMPLE = Path(__file__).parent.parent / "examples" / "sample_model.ifc"


@pytest.fixture
def sample():
    return ifcopenshell.open(str(SAMPLE))


def wall(model: ifcopenshell.file, name: str) -> ifcopenshell.entity_instance:
    return next(w for w in model.by_type("IfcWall") if w.Name == name)


def test_box_volume_area_and_bounds():
    shape = mesh.box(1, 2, 3, 2, 3, 4)
    assert shape.volume == pytest.approx(24)
    assert shape.area == pytest.approx(2 * (6 + 8 + 12))
    assert shape.minimum == [1, 2, 3] and shape.maximum == [3, 5, 7]
    assert shape.moved(1, 0, 0).minimum == [2, 2, 3]


@pytest.mark.parametrize(
    ("operation", "volume"), [("union", 15), ("difference", 7), ("intersection", 1)]
)
def test_boolean_of_two_overlapping_cubes(operation, volume):
    a, b = mesh.box(0, 0, 0, 2, 2, 2), mesh.box(1, 1, 1, 2, 2, 2)
    assert mesh.boolean([a], [b], operation).volume == pytest.approx(volume)


def test_intersection_without_overlap_is_empty():
    assert (
        mesh.boolean([mesh.box(0, 0, 0, 1, 1, 1)], [mesh.box(5, 5, 5, 1, 1, 1)], "intersection")
        is None
    )


def test_element_mesh_is_in_world_coordinates(sample):
    west = mesh.element_mesh(wall(sample, "Wall West"))
    assert west.volume == pytest.approx(0.3 * 6 * 3)
    assert west.minimum == pytest.approx([0, 0, 0]) and west.maximum == pytest.approx([0.3, 6, 3])


def test_union_of_walls_back_into_ifc(sample):
    south, west = wall(sample, "Wall South"), wall(sample, "Wall West")
    union = mesh.boolean([mesh.element_mesh(south), mesh.element_mesh(west)], [], "union")
    assert union.volume == pytest.approx(9 + 5.4 - 0.27)  # corner counted once

    parts = DeconstructElement("d").run(south)
    new = CreateElement("c").run(
        sample, "IfcWall", "Corner", union, parts["container"], parts["psets"]
    )["element"]
    again = mesh.element_mesh(new)
    assert again.volume == pytest.approx(union.volume, rel=1e-6)
    assert again.maximum == pytest.approx([10, 6, 3])
    info = DeconstructElement("d").run(new)
    assert info["container"].Name == "EG"
    assert info["psets"]["Pset_WallCommon"]["IsExternal"] is True


def test_create_element_in_empty_model_adds_project_and_units():
    model = ifcopenshell.file(schema="IFC4")
    slab = CreateElement("c").run(
        model,
        "IfcSlab",
        "S",
        mesh.box(0, 0, 0, 2, 3, 0.2),
        None,
        {"Pset_SlabCommon.IsExternal": True},
    )["element"]
    assert model.by_type("IfcProject")
    assert mesh.element_mesh(slab).volume == pytest.approx(1.2)  # mm units handled


def test_create_element_ifc2x3_gives_a_clear_error():
    with pytest.raises(ValueError, match="owner history"):
        CreateElement("c").run(ifcopenshell.file(schema="IFC2X3"), "IfcWall", "W", None, None, None)


def test_deconstruct_location_in_metres(sample):
    assert DeconstructElement("d").run(wall(sample, "Wall East"))["location"] == pytest.approx(
        [10, 0, 0]
    )


def test_properties_nested_and_flat():
    nested = {"Pset_A": {"X": 1, "id": 7, "Empty": None}}
    assert list(iter_properties(nested)) == [("Pset_A", "X", 1)]
    assert list(iter_properties({"Pset_B.Y": "z"})) == [("Pset_B", "Y", "z")]
    with pytest.raises(ValueError):
        list(iter_properties({"NoDot": 1}))


def test_geometry_is_sent_as_summary():
    data = to_json(mesh.box(0, 0, 0, 1, 1, 1))
    assert data == {"kind": "geometry", "vertices": 8, "triangles": 12, "volume": 1.0}
