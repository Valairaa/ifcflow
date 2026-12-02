# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Tests for the hand-written IFC nodes, using a real (tiny) IFC file."""

from __future__ import annotations

import ifcopenshell
import pytest

from ifcwizard.core import Edge, Engine, Graph, NodeInstance


def select_graph(path, query) -> Graph:
    return Graph(
        nodes=[
            NodeInstance("load", "ifc.load", values={"path": str(path)}),
            NodeInstance("sel", "ifc.select", values={"query": query}),
            NodeInstance("prop", "ifc.get_property"),
        ],
        edges=[
            Edge("load", "file", "sel", "file"),
            Edge("sel", "elements", "prop", "element"),
        ],
    )


def test_load_shows_schema(small_model):
    results = Engine().run(select_graph(small_model, "IfcWall"))
    assert results["load"].outputs["schema"] == "IFC4"


def test_selector_and_property_per_element(small_model):
    results = Engine().run(select_graph(small_model, "IfcWall"))
    assert results["sel"].outputs["count"] == 2
    # GetProperty has item access -> one value per wall
    assert results["prop"].outputs["value"] == [True, False]


def test_selector_with_property_filter(small_model):
    results = Engine().run(select_graph(small_model, "IfcWall, Pset_WallCommon.IsExternal=TRUE"))
    assert [e.Name for e in results["sel"].outputs["elements"]] == ["Wall A"]


def test_set_property_and_save(small_model, tmp_path):
    out_path = tmp_path / "out.ifc"
    graph = select_graph(small_model, "IfcSlab")
    graph.nodes += [
        NodeInstance(
            "set",
            "ifc.set_property",
            values={"pset": "Pset_Custom", "property": "Checked", "value": True},
        ),
        NodeInstance("save", "ifc.save", values={"path": str(out_path)}),
    ]
    graph.edges += [
        Edge("load", "file", "set", "file"),
        Edge("sel", "elements", "set", "elements"),
        # Save takes the file FROM Set Property -> it runs after the edit.
        Edge("set", "file", "save", "file"),
    ]
    results = Engine().run(graph)
    assert results["set"].status == "ok", results["set"].error

    reopened = ifcopenshell.open(str(out_path))
    slab = reopened.by_type("IfcSlab")[0]
    assert ifcopenshell.util.element.get_pset(slab, "Pset_Custom", "Checked") is True


def test_missing_file_gives_clear_error(tmp_path):
    results = Engine().run(select_graph(tmp_path / "nope.ifc", "IfcWall"))
    assert results["load"].status == "error"
    assert "File not found" in results["load"].error


def test_only_the_script_node_is_marked_as_running_code():
    from ifcwizard.core.registry import registry

    flagged = [spec["type_id"] for spec in registry.specs() if spec["runs_code"]]
    assert flagged == ["script.python"]


def test_remove_walls_together_with_their_openings():
    """Removing a wall removes its openings: those must not be removed again (crashed)."""
    import ifcopenshell.api.feature
    import ifcopenshell.api.root

    from ifcwizard.nodes.elements import RemoveElements

    model = ifcopenshell.file(schema="IFC4")
    wall = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall", name="W")
    opening = ifcopenshell.api.root.create_entity(model, ifc_class="IfcOpeningElement")
    ifcopenshell.api.feature.add_feature(model, feature=opening, element=wall)
    result = RemoveElements("r").run(model, [wall, opening])
    assert result["count"] == 2
    assert not model.by_type("IfcWall") and not model.by_type("IfcOpeningElement")


def test_convert_length_unit_with_a_currency():
    """IfcOpenShell 0.8.5 fails on units without UnitType (currencies such as CHF)."""
    import ifcopenshell.api.root
    import ifcopenshell.api.unit
    import ifcopenshell.util.unit

    from ifcwizard.nodes.patch import ConvertLengthUnit

    model = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject")
    ifcopenshell.api.unit.assign_unit(model)
    chf = ifcopenshell.api.unit.add_monetary_unit(model, currency="CHF")
    ifcopenshell.api.unit.assign_unit(model, units=[chf])
    converted = ConvertLengthUnit("c").run(model, "MILLIMETER")["file"]
    assert ifcopenshell.util.unit.calculate_unit_scale(converted) == pytest.approx(0.001)
    units = ifcopenshell.util.unit.get_unit_assignment(converted).Units
    assert [u.Currency for u in units if u.is_a("IfcMonetaryUnit")] == ["CHF"]
    assert chf in ifcopenshell.util.unit.get_unit_assignment(model).Units  # original kept


def test_change_schema_explains_what_ifc2x3_cannot_hold():
    import ifcopenshell.api.root

    from ifcwizard.nodes.patch import ChangeSchema

    model = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject")
    model.createIfcPolygonalFaceSet(
        model.createIfcCartesianPointList3D([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]),
        None,
        [model.createIfcIndexedPolygonalFace([1, 2, 3])],
        None,
    )
    with pytest.raises(ValueError, match="no counterpart.*IfcPolygonalFaceSet"):
        ChangeSchema("c").run(model, "IFC2X3")


def test_select_understands_everyday_words_and_explains_mistakes(small_model):
    from ifcwizard import words
    from ifcwizard.nodes.ifc import SelectElements

    assert words.to_query("Wände") == "IfcWall"
    assert words.to_query("doors, fenêtres") == "IfcDoor, IfcWindow"
    assert words.to_query("Wände, Pset_WallCommon.IsExternal=TRUE") == (
        "IfcWall, Pset_WallCommon.IsExternal=TRUE"
    )
    model = ifcopenshell.open(str(small_model))
    assert SelectElements("s").run(model, "Decken")["count"] == 1  # the slab
    assert SelectElements("s").run(model, "walls")["count"] == 2
    with pytest.raises(ValueError, match="not a query Select Elements understands"):
        SelectElements("s").run(model, "Kühlschränke")
