# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Tests for the hand-written IFC nodes, using a real (tiny) IFC file."""

from __future__ import annotations

import ifcopenshell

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
