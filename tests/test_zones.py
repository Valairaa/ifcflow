# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Zones from Spaces: zone groups and zone volumes from the space model."""

from __future__ import annotations

import ifcopenshell
import ifcopenshell.util.element
import pytest

from ifcwizard.mesh import box, element_mesh
from ifcwizard.nodes.elements import CreateElement
from ifcwizard.nodes.structure import CreateProject
from ifcwizard.nodes.zones import ZONE_PSET, ZonesFromSpaces, floor_area


def space_model(schema="IFC4"):
    """Two storeys; apartment A = 2 spaces on EG, B = 1 space on EG + 1 on OG, 1 without value."""
    model = ifcopenshell.file(schema=schema)
    eg, og = CreateProject("p").run(model, "P", "S", "B", "EG, OG", "0, 3")["storeys"]
    spaces = {}
    for name, geometry, storey, apartment in (
        ("Wohnen", box(0, 0, 0, 4, 5, 2.6), eg, "A"),
        ("Kochen", box(4, 0, 0, 4, 5, 2.6), eg, "A"),
        ("Zimmer", box(8, 0, 0, 3, 5, 2.6), eg, "B"),
        ("Galerie", box(8, 0, 3, 3, 5, 2.4), og, "B"),
        ("Treppe", box(11, 0, 0, 2, 5, 5.4), eg, None),
    ):
        props = {"Pset_SpaceCommon.Reference": apartment} if apartment else None
        spaces[name] = CreateElement("c").run(model, "IfcSpace", name, geometry, storey, props)[
            "element"
        ]
    return model, (eg, og), spaces


def test_floor_area_of_a_box():
    assert floor_area(box(0, 0, 0, 4, 5, 2.6)) == pytest.approx(20)


def test_zones_group_and_melt_spaces():
    model, (eg, og), spaces = space_model()
    result = ZonesFromSpaces("z").run(model, None, "Pset_SpaceCommon.Reference", "THERMAL", True)
    assert result["table"] == [
        {"Zone": "A", "Spaces": 2, "FloorArea": 40.0, "Volume": 104.0},
        {"Zone": "B", "Spaces": 2, "FloorArea": 30.0, "Volume": 75.0},
    ]
    assert result["skipped"] == [spaces["Treppe"]]
    zone_a, zone_b = result["zones"]
    assert zone_a.is_a("IfcZone") and zone_a.Name == "A"
    assert {s.Name for s in ifcopenshell.util.element.get_grouped_by(zone_a)} == {
        "Wohnen",
        "Kochen",
    }
    body_a, body_b = result["volumes"]
    assert body_a.is_a("IfcSpatialZone") and body_a.PredefinedType == "THERMAL"
    melted = element_mesh(body_a)
    assert melted.volume == pytest.approx(104.0)
    assert (melted.minimum, melted.maximum) == (
        pytest.approx([0, 0, 0]),
        pytest.approx([8, 5, 2.6]),
    )
    assert ifcopenshell.util.element.get_pset(body_b, ZONE_PSET) | {"id": 0} == {
        "SpaceCount": 2,
        "FloorArea": 30.0,
        "Volume": 75.0,
        "id": 0,
    }
    # Zone B spans two storeys: referenced in both.
    referenced = {
        rel.RelatingStructure
        for rel in model.by_type("IfcRelReferencedInSpatialStructure")
        if body_b in rel.RelatedElements
    }
    assert referenced == {eg, og}


def test_zones_without_melting_and_only_given_spaces():
    model, _, spaces = space_model()
    given = [spaces["Wohnen"], spaces["Kochen"]]
    result = ZonesFromSpaces("z").run(
        model, given, "Pset_SpaceCommon.Reference", "FIRESAFETY", False
    )
    assert [r["Zone"] for r in result["table"]] == ["A"]
    rep = result["volumes"][0].Representation.Representations[0]
    assert len(rep.Items) == 2  # one body per space


def test_ifc2x3_gets_zone_groups_only():
    model, _, _ = space_model("IFC2X3")
    result = ZonesFromSpaces("z").run(model, None, "Pset_SpaceCommon.Reference", "OCCUPANCY", True)
    assert [z.is_a() for z in result["zones"]] == ["IfcZone", "IfcZone"]
    assert result["volumes"] == []
    assert ifcopenshell.util.element.get_pset(result["zones"][0], ZONE_PSET, "Volume") == 104.0


def test_unknown_purpose_and_no_spaces():
    model, _, _ = space_model()
    with pytest.raises(ValueError, match="Unknown purpose"):
        ZonesFromSpaces("z").run(model, None, "Name", "NOPE", True)
    with pytest.raises(ValueError, match="no spaces"):
        ZonesFromSpaces("z").run(ifcopenshell.file(schema="IFC4"), None, "Name", "THERMAL", True)
