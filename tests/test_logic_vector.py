# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Logic (if/else, and/or/not) and vector nodes."""

from __future__ import annotations

import json

import pytest

from ifcwizard import mesh
from ifcwizard.core import Engine, Graph
from ifcwizard.core.registry import registry
from ifcwizard.nodes import load_builtin_nodes
from ifcwizard.nodes.logic import truthy
from ifcwizard.serialize import to_json
from ifcwizard.vector import Vector, as_vector

load_builtin_nodes(include_generated=False, include_plugins=False)


def node(type_id: str, **inputs):
    return registry.get(type_id)("n").run(**inputs)


def run_graph(nodes: list[dict], edges: list[tuple[str, str, str, str]]) -> dict:
    graph = Graph.from_dict(
        {
            "format_version": 1,
            "nodes": nodes,
            "edges": [
                {"source": s, "source_port": sp, "target": t, "target_port": tp}
                for s, sp, t, tp in edges
            ],
        }
    )
    results = Engine(registry).run(graph)
    assert all(r.status == "ok" for r in results.values()), {k: r.error for k, r in results.items()}
    return {k: r.outputs for k, r in results.items()}


# --- Logic --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [(True, True), (0, False), ("false", False), ("Nein", False), ("yes", True), ([], False)],
)
def test_truthy(value, expected):
    assert truthy(value) is expected


def test_logic_nodes():
    assert node("logic.and", a=True, b="false")["result"] is False
    assert node("logic.or", a=False, b=1)["result"] is True
    assert node("logic.not", value=False)["result"] is True
    assert node("logic.all_any", values=[True, False], mode="any")["result"] is True
    assert node("logic.all_any", values=[True, False], mode="all")["true_count"] == 1


def test_if_else_works_per_item():
    """A list of conditions picks per item, like Grasshopper's Pick'n'Choose."""
    out = run_graph(
        [
            {"id": "c", "type": "params.panel", "values": {"data": [True, False, True]}},
            {"id": "if", "type": "logic.if", "values": {"then": "EI60", "else": "EI30"}},
        ],
        [("c", "data", "if", "condition")],
    )
    assert out["if"]["result"] == ["EI60", "EI30", "EI60"]


# --- Vectors ----------------------------------------------------------------------------


def test_as_vector_accepts_typed_text_and_lists():
    assert as_vector("0, 0, 1") == Vector(0, 0, 1)
    assert as_vector("-1.5; 2e1 3") == Vector(-1.5, 20, 3)
    assert as_vector([1, 2, 3]) == as_vector({"x": 1, "y": 2, "z": 3})
    with pytest.raises(ValueError):
        as_vector("1, 2")


def test_vector_math():
    assert node("vec.math", a="1,0,0", operation="a × b (cross)", b="0,1,0")["vector"] == (0, 0, 1)
    assert node("vec.dot", a="1,0,0", b="0,1,0")["result"] == 0
    assert node("vec.angle", a="1,0,0", b="0,1,0")["degrees"] == pytest.approx(90)
    turned = node("vec.rotate", vector="1,0,0", axis="0,0,1", degrees=90)["vector"]
    assert turned == pytest.approx((0, 1, 0))
    assert node("vec.distance", a="0,0,0", b="3,4,0")["distance"] == pytest.approx(5)
    assert node("vec.unit", vector="0,0,5")["vector"] == (0, 0, 1)
    assert node("vec.deconstruct", vector="1,2,2")["length"] == pytest.approx(3)
    assert to_json(Vector(1, 2, 3)) == {"kind": "vector", "x": 1, "y": 2, "z": 3}


def test_vector_stays_one_value_in_lists():
    """A vector is never split into its 3 numbers by the list matching."""
    out = run_graph(
        [
            {"id": "v", "type": "vec.vector", "values": {"x": [1, 2], "y": 0, "z": 0}},
            {"id": "l", "type": "vec.deconstruct", "values": {}},
        ],
        [("v", "vector", "l", "vector")],
    )
    assert out["l"]["x"] == [1, 2]
    assert json.dumps(to_json(out["v"]["vector"]))  # serialisable


def test_surface_normals_of_a_box():
    box = mesh.box(0, 0, 0, 2, 3, 4)
    merged = node("vec.normals", geometry=box, merge=True)
    assert sorted(merged["normals"]) == sorted(
        [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    )
    top = merged["normals"].index((0, 0, 1))
    assert merged["areas"][top] == pytest.approx(6)
    assert merged["centers"][top] == pytest.approx((1, 1.5, 4))
    assert len(node("vec.normals", geometry=box, merge=False)["normals"]) == 12


def test_move_geometry_along_a_vector():
    box = mesh.box(0, 0, 0, 1, 1, 1)
    moved = node("geom.move", geometry=box, dx=1, dy=0, dz=0, vector="0, 0, 2")["geometry"]
    assert moved.minimum == [1, 0, 2]
    info = node("geom.info", geometry=moved)
    assert info["center"] == pytest.approx((1.5, 0.5, 2.5))
