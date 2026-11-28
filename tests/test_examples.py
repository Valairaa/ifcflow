# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""Make sure the example graphs stay valid when nodes change."""

from __future__ import annotations

from pathlib import Path

import pytest

from ifcflow.core import Engine, Graph
from ifcflow.core.registry import registry
from ifcflow.nodes import load_builtin_nodes

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").glob("*.json"))


@pytest.fixture(scope="module", autouse=True)
def _all_nodes():
    load_builtin_nodes(include_plugins=False)


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_example_uses_only_known_nodes(path):
    graph = Graph.load(path)
    for node in graph.nodes:
        assert node.type in registry, f"{path.name}: unknown node {node.type}"


def test_create_walls_example_runs():
    results = Engine(registry).run(Graph.load(EXAMPLES[0].parent / "create_walls.json"))
    assert all(r.status == "ok" for r in results.values()), results
    assert results["panel"].outputs["data"] == [True, False, True]


def test_rules_example_applies_rules_top_to_bottom():
    results = Engine(registry).run(Graph.load(EXAMPLES[0].parent / "rules_from_table.json"))
    assert all(r.status == "ok" for r in results.values())
    rows = {r["Name"]: r for r in results["result"].outputs["data"]}
    assert rows["Wall A"]["Pset_WallCommon.FireRating"] == "EI60"
    assert rows["Wall B"]["Pset_WallCommon.FireRating"] is None
