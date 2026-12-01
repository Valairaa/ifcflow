# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Types, materials and classification nodes."""

from __future__ import annotations

from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element
import pytest

from ifcwizard.nodes.classify import (
    AddClassification,
    AssignMaterial,
    AssignType,
    CreateType,
    GetClassification,
)
from ifcwizard.nodes.ifc import GetProperty, write_property

SAMPLE = Path(__file__).parent.parent / "examples" / "sample_model.ifc"


@pytest.fixture
def model():
    return ifcopenshell.open(str(SAMPLE))


def test_type_properties_are_inherited(model):
    walls = model.by_type("IfcWall")
    wall_type = CreateType("t").run(model, "IfcWallType", "Concrete 30")["type"]
    write_property(model, wall_type, "Pset_WallCommon", "FireRating", "REI90")
    AssignType("a").run(model, walls, wall_type)
    assert ifcopenshell.util.element.get_type(walls[0]) == wall_type
    assert GetProperty("g").run(walls[0], "Pset_WallCommon", "FireRating")["value"] == "REI90"
    assert walls[0].Representation is not None  # own shape is kept
    with pytest.raises(ValueError, match="not a type class"):
        CreateType("t").run(model, "IfcWall", "x")


def test_materials_by_name_reused_and_replaced(model):
    walls = model.by_type("IfcWall")[:3]
    AssignMaterial("m").run(model, walls, ["Concrete", "Wood"], None)  # last value repeats
    names = [[m.Name for m in ifcopenshell.util.element.get_materials(w)] for w in walls]
    assert names == [["Concrete"], ["Wood"], ["Wood"]]
    AssignMaterial("m").run(model, walls[:1], "Wood", None)
    assert [m.Name for m in ifcopenshell.util.element.get_materials(walls[0])] == ["Wood"]
    assert len(model.by_type("IfcMaterial")) == 2  # "Wood" was not created twice


def test_classification_codes_per_element(model):
    walls = model.by_type("IfcWall")[:2]
    AddClassification("c").run(model, walls, "eBKP-H", ["C 2.1", "C 2.2"], "Wall")
    AddClassification("c").run(model, walls[:1], "eBKP-H", "C 2.1", None)
    assert len(model.by_type("IfcClassification")) == 1  # system reused
    info = GetClassification("g").run(walls[1], None)
    assert info["code"] == "C 2.2" and info["systems"] == ["eBKP-H"]
    assert GetClassification("g").run(walls[1], "Uniclass")["codes"] == []


def test_classification_inherited_from_type(model):
    wall = model.by_type("IfcWall")[0]
    wall_type = CreateType("t").run(model, "IfcWallType", "T")["type"]
    AssignType("a").run(model, [wall], wall_type)
    AddClassification("c").run(model, [wall_type], "eBKP-H", "C 2.1", None)
    assert GetClassification("g").run(wall, None)["codes"] == ["C 2.1"]
