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


def test_change_class_keeps_identity_and_checks_the_schema(small_model):
    import ifcopenshell.util.element

    from ifcwizard.nodes.classify import ChangeClass

    model = ifcopenshell.open(str(small_model))
    wall = next(w for w in model.by_type("IfcWall") if w.Name == "Wall A")
    guid = wall.GlobalId
    new = ChangeClass("c").run(model, [wall], "IfcCovering", "CLADDING")["elements"][0]
    assert new.is_a("IfcCovering") and new.PredefinedType == "CLADDING"
    assert new.GlobalId == guid and new.Name == "Wall A"
    assert ifcopenshell.util.element.get_pset(new, "Pset_WallCommon", "IsExternal") is True
    with pytest.raises(ValueError, match="IfcNothing does not exist in IFC4"):
        ChangeClass("c").run(model, model.by_type("IfcSlab"), "IfcNothing")


def test_classify_by_table_reports_each_rule(small_model):
    import ifcopenshell.api.root

    from ifcwizard.nodes.classify import ClassifyByTable

    model = ifcopenshell.open(str(small_model))
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject")  # systems need one
    rules = [
        {"Abfrage": "IfcWall, Pset_WallCommon.IsExternal=TRUE", "Code": "C 2.1", "Bezeichnung": "Aussenwand"},  # noqa: E501
        {"Abfrage": "IfcSlab", "Code": "C 4.1", "Bezeichnung": "Decke", "System": "Mein System"},
        {"Abfrage": "IfcWall,,", "Code": "X"},
        {"Abfrage": "IfcWall"},
    ]  # fmt: skip
    report = ClassifyByTable("t").run(model, rules, "eBKP-H")["report"]
    assert [r["Elements"] for r in report[:2]] == [1, 1]
    assert report[2]["Status"].startswith("invalid query")
    assert report[3]["Status"] == "skipped: Query/Code missing"
    systems = {c.Name for c in model.by_type("IfcClassification")}
    assert systems == {"eBKP-H", "Mein System"}
    codes = {r.Identification: r.Name for r in model.by_type("IfcClassificationReference")}
    assert codes == {"C 2.1": "Aussenwand", "C 4.1": "Decke"}


def test_change_class_of_elements_sharing_a_type():
    """IfcOpenShell also changes the type and its other elements: no stale objects (crashed)."""
    import ifcopenshell.api.root
    import ifcopenshell.api.type

    from ifcwizard.nodes.classify import ChangeClass

    model = ifcopenshell.file(schema="IFC4")
    proxies = [
        ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingElementProxy", name=n)
        for n in ("P1", "P2", "P3")
    ]
    kind = ifcopenshell.api.root.create_entity(model, ifc_class="IfcBuildingElementProxyType")
    ifcopenshell.api.type.assign_type(model, related_objects=proxies, relating_type=kind)
    result = ChangeClass("c").run(model, proxies, "IfcWall")["elements"]
    assert [(e.is_a(), e.Name) for e in result] == [("IfcWall", n) for n in ("P1", "P2", "P3")]
    assert ifcopenshell.util.element.get_type(result[2]).is_a("IfcWallType")
