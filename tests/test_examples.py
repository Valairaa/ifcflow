# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Make sure the example graphs stay valid when nodes change."""

from __future__ import annotations

from pathlib import Path

import pytest

from ifcwizard.core import Engine, Graph
from ifcwizard.core.registry import registry
from ifcwizard.nodes import load_builtin_nodes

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


@pytest.mark.parametrize(
    ("example", "check"),
    [
        ("clash_pipes_walls.json", lambda r: r["clash"].outputs["count"] == 2),
        ("ifc_to_excel.json", lambda r: len(r["table"].outputs["rows"]) == 5),
        ("merge_walls.json", lambda r: abs(r["union"].outputs["volume"] - 27.72) < 1e-6),
    ],
)
def test_sample_model_examples(example, check, tmp_path, monkeypatch):
    """Examples that use examples/sample_model.ifc run in a fresh workspace."""
    import shutil

    shutil.copy(EXAMPLES[0].parent / "sample_model.ifc", tmp_path)
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    results = Engine(registry).run(Graph.load(EXAMPLES[0].parent / example))
    assert all(r.status == "ok" for r in results.values()), {
        k: r.error for k, r in results.items() if r.error
    }
    assert check(results)
    assert any(
        p.suffix in (".xlsx", ".ifc") and p.name != "sample_model.ifc" for p in tmp_path.iterdir()
    )


def test_editing_graph_gives_the_same_result_every_run():
    """A graph that edits the model starts from a fresh model on every run."""
    engine = Engine(registry)
    graph = Graph.load(EXAMPLES[0].parent / "create_walls.json")
    for _ in range(3):
        results = engine.run(graph)
        assert len(results["new"].outputs["file"].by_type("IfcWall")) == 3
        assert results["select"].cached is False  # must see the new model


def test_read_only_graph_stays_cached(tmp_path, monkeypatch):
    """Nothing edits the model, so Load IFC is not opened again."""
    import shutil

    shutil.copy(EXAMPLES[0].parent / "sample_model.ifc", tmp_path)
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    engine = Engine(registry)
    graph = Graph.load(EXAMPLES[0].parent / "clash_pipes_walls.json")
    engine.run(graph)
    assert engine.run(graph)["load"].cached is True
