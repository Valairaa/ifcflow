# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Tests for the engine: order, list matching, caching and errors."""

from __future__ import annotations

import pytest

from ifcwizard.core import Edge, Engine, Graph, GraphError, NodeInstance
from ifcwizard.core.matching import call_matched


def math_graph(a, b, op="+") -> Graph:
    """Two number inputs wired into a Math node."""
    return Graph(
        nodes=[
            NodeInstance("a", "params.panel", values={"data": a}),
            NodeInstance("b", "params.panel", values={"data": b}),
            NodeInstance("m", "math.operation", values={"operation": op}),
        ],
        edges=[Edge("a", "data", "m", "a"), Edge("b", "data", "m", "b")],
    )


def test_simple_math():
    results = Engine().run(math_graph(2, 3))
    assert results["m"].status == "ok"
    assert results["m"].outputs["result"] == 5


def test_longest_list_matching():
    results = Engine().run(math_graph([1, 2, 3], [10, 20]))
    assert results["m"].outputs["result"] == [11, 22, 23]


def test_nested_lists_keep_structure():
    out = call_matched(lambda a: {"r": a * 2}, {"a": [[1, 2], [3]]}, ["a"], ["r"])
    assert out == {"r": [[2, 4], [6]]}


def test_passthrough_output_stays_single_value():
    shared = object()
    out = call_matched(
        lambda a, f: {"r": a, "f": f}, {"a": [1, 2], "f": shared}, ["a", "f"], ["r", "f"], ["f"]
    )
    assert out == {"r": [1, 2], "f": shared}


def test_error_is_reported_on_node_and_downstream_is_skipped():
    graph = math_graph(1, 0, op="/")
    graph.nodes.append(NodeInstance("p", "params.panel"))
    graph.edges.append(Edge("m", "result", "p", "data"))
    results = Engine().run(graph)
    assert results["m"].status == "error"
    assert "ZeroDivisionError" in results["m"].error
    assert results["p"].status == "skipped"


def test_cache_is_used_when_nothing_changed():
    engine = Engine()
    graph = math_graph(2, 3)
    engine.run(graph)
    second = engine.run(graph)
    assert second["m"].cached is True
    graph.node("a").values["data"] = 5
    third = engine.run(graph)
    assert third["m"].cached is False
    assert third["m"].outputs["result"] == 8


def test_disabled_node():
    graph = math_graph(2, 3)
    graph.node("m").enabled = False
    assert Engine().run(graph)["m"].status == "disabled"


def test_cycle_is_rejected():
    graph = math_graph(1, 2)
    graph.edges.append(Edge("m", "result", "a", "data"))
    with pytest.raises(GraphError):
        Engine().run(graph)


def test_graph_json_roundtrip(tmp_path):
    graph = math_graph(1, 2)
    path = tmp_path / "g.json"
    graph.save(path)
    assert Graph.load(path).to_dict() == graph.to_dict()


def test_changed_input_file_invalidates_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    (tmp_path / "t.json").write_text("[1]")
    engine = Engine()
    graph = Graph(nodes=[NodeInstance("r", "data.read_json", values={"path": "t.json"})])
    assert engine.run(graph)["r"].outputs["data"] == [1]
    assert engine.run(graph)["r"].cached is True
    (tmp_path / "t.json").write_text("[1, 2]")
    second = engine.run(graph)["r"]
    assert second.cached is False and second.outputs["data"] == [1, 2]


def test_missing_input_explains_what_to_connect():
    """An empty required input: the node waits and suggests a node that fills it."""
    from ifcwizard.nodes import load_builtin_nodes

    load_builtin_nodes(include_generated=False, include_plugins=False)
    graph = Graph.from_dict(
        {
            "format_version": 1,
            "nodes": [
                {"id": "sel", "type": "ifc.select", "values": {"query": "IfcWall"}},
                {"id": "info", "type": "ifc.element_info", "values": {}},
            ],
            "edges": [
                {
                    "source": "sel",
                    "source_port": "elements",
                    "target": "info",
                    "target_port": "element",
                }
            ],
        }
    )
    from ifcwizard.core.registry import registry as builtin

    results = Engine(builtin).run(graph)
    assert results["sel"].status == "skipped"
    assert results["sel"].hint == {
        "kind": "missing_input",
        "port": "file",
        "type": "ifc_file",
        "suggest": "ifc.load",
        "widget": None,
    }
    assert results["info"].hint == {"kind": "upstream", "node": "sel"}
