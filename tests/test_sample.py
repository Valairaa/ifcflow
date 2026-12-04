# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""ifcwizard/sample.py: a model with only the elements in a box."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.feature
import ifcopenshell.api.root
import ifcopenshell.util.element as util
import pytest

from ifcwizard import web
from ifcwizard.sample import extract

SAMPLE = Path(__file__).parent.parent / "examples" / "sample_building.ifc"


def without_ids(value):
    """get_psets names the express ids, which differ in the new model."""
    if isinstance(value, dict):
        return {k: without_ids(v) for k, v in value.items() if k != "id"}
    return value


@pytest.fixture()
def building():
    return ifcopenshell.open(str(SAMPLE))


def test_the_sample_keeps_what_the_nodes_read(building):
    walls = [w for w in building.by_type("IfcWall") if util.get_container(w).Name == "EG"]
    part = extract(building, [w.id() for w in walls])

    assert {w.GlobalId for w in part.by_type("IfcWall")} == {w.GlobalId for w in walls}
    for wall in part.by_type("IfcWall"):
        original = building.by_guid(wall.GlobalId)
        assert without_ids(util.get_psets(wall)) == without_ids(util.get_psets(original))
        assert util.get_container(wall).Name == "EG"
        assert util.get_material(wall).is_a() == util.get_material(original).is_a()
    # the whole structure, but no rooms or slabs outside the sample
    assert len(part.by_type("IfcBuildingStorey")) == 3
    assert part.by_type("IfcSpace") == part.by_type("IfcSlab") == []
    assert part.by_type("IfcProject")[0].UnitsInContext is not None


def test_relationships_keep_only_their_members_in_the_sample(building):
    wall = building.by_type("IfcWall")[0]
    part = extract(building, [wall.id()])
    contained = [r for r in part.by_type("IfcRelContainedInSpatialStructure")]
    assert [e.GlobalId for r in contained for e in r.RelatedElements] == [wall.GlobalId]
    # no relationship is left without members (other walls' psets, the slabs' material)
    for rel in part.by_type("IfcRelationship"):
        assert all(v != () for v in rel), rel
    assert len(part.by_type("IfcRelDefinesByProperties")) < len(
        building.by_type("IfcRelDefinesByProperties")
    )


def test_openings_and_the_whole_assembly_come_along():
    model = ifcopenshell.file(schema="IFC4")
    create = ifcopenshell.api.root.create_entity
    wall = create(model, ifc_class="IfcWall")
    opening = create(model, ifc_class="IfcOpeningElement")
    ifcopenshell.api.feature.add_feature(model, feature=opening, element=wall)
    window = create(model, ifc_class="IfcWindow")
    ifcopenshell.api.feature.add_filling(model, opening=opening, element=window)
    curtain = create(model, ifc_class="IfcCurtainWall")
    plates = [create(model, ifc_class="IfcPlate") for _ in range(3)]
    ifcopenshell.api.aggregate.assign_object(model, products=plates, relating_object=curtain)

    part = extract(model, [wall.id(), plates[0].id()])

    assert len(part.by_type("IfcOpeningElement")) == 1  # it shapes the wall
    assert part.by_type("IfcRelVoidsElement")
    assert part.by_type("IfcWindow") == part.by_type("IfcRelFillsElement") == []
    assert len(part.by_type("IfcPlate")) == 3  # an assembly is taken whole
    assert len(part.by_type("IfcRelAggregates")[0].RelatedObjects) == 3


def test_web_writes_the_sample_next_to_the_model(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    shutil.copy(SAMPLE, tmp_path / "building.ifc")
    wall = ifcopenshell.open(str(SAMPLE)).by_type("IfcWall")[0]

    answer = json.loads(web.sample("building.ifc", json.dumps([wall.id(), 999999, "x"])))

    assert answer == {"path": "building.sample.ifc", "elements": 1}
    written = ifcopenshell.open(str(tmp_path / "building.sample.ifc"))
    assert [w.GlobalId for w in written.by_type("IfcWall")] == [wall.GlobalId]
