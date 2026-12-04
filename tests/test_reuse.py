# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""core/reuse.py: the next run takes back the edits instead of opening the model again."""

from __future__ import annotations

import ifcopenshell
import ifcopenshell.util.element as util
import pytest

from ifcwizard.core import Edge, Engine, Graph, NodeInstance, reuse
from ifcwizard.core.registry import registry
from ifcwizard.nodes import load_builtin_nodes
from ifcwizard.scene import model_key


@pytest.fixture(autouse=True)
def nodes():
    load_builtin_nodes(include_generated=False, include_plugins=False)


@pytest.fixture()
def workspace(small_model, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(small_model.parent))
    return small_model


def editing(value: str | None) -> Graph:
    """Load -> Select walls -> Set Property (None: without the Set Property step)."""
    nodes = [
        NodeInstance("load", "ifc.load", values={"path": "small.ifc"}),
        NodeInstance("walls", "ifc.select", values={"query": "IfcWall"}),
    ]
    edges = [Edge("load", "file", "walls", "file")]
    if value is not None:
        values = {"pset": "Pset_Test", "property": "Rating", "value": value}
        nodes.append(NodeInstance("set", "ifc.set_property", values=values))
        edges += [Edge("load", "file", "set", "file"), Edge("walls", "elements", "set", "elements")]
    return Graph(nodes=nodes, edges=edges)


def ratings(model: ifcopenshell.file) -> list:
    return [util.get_psets(w).get("Pset_Test", {}).get("Rating") for w in model.by_type("IfcWall")]


def test_the_next_run_reuses_the_model_as_it_was_opened(workspace):
    engine = Engine(registry)
    engine.run(editing("EI30"))
    second = engine.run(editing("EI60"))

    assert second["load"].cached is True  # not opened again
    model = second["load"].outputs["file"]
    assert ratings(model) == ["EI60", "EI60"]
    # the same model as from a fresh start: no second pset from the first run
    fresh = Engine(registry).run(editing("EI60"))["load"].outputs["file"]
    assert len(list(model)) == len(list(fresh))


def test_without_the_editing_step_the_model_is_as_opened(workspace):
    """Failed before: Load IFC came from the cache with the last run's edits."""
    engine = Engine(registry)
    engine.run(editing("EI30"))
    results = engine.run(editing(None))
    assert results["load"].cached is True
    assert ratings(results["load"].outputs["file"]) == [None, None]


def test_too_many_edits_open_the_model_again(workspace, monkeypatch):
    monkeypatch.setattr(reuse, "MAX_OPERATIONS", 3)
    engine = Engine(registry)
    engine.run(editing("EI30"))
    second = engine.run(editing("EI60"))
    assert second["load"].cached is False
    assert ratings(second["load"].outputs["file"]) == ["EI60", "EI60"]


def test_a_take_back_that_leaves_differences_is_refused(monkeypatch):
    model = ifcopenshell.file(schema="IFC4")
    wall = model.createIfcWall(ifcopenshell.guid.new(), Name="A")
    reuse.record(model, opened=True)
    wall.Name = "B"
    monkeypatch.setattr(model.transaction, "rollback", lambda: None)  # takes nothing back

    assert reuse.is_edited(model)
    assert reuse.restore(model) is False


def test_a_model_taken_back_gets_a_new_key_for_the_3d_view():
    model = ifcopenshell.file(schema="IFC4")
    reuse.record(model, opened=True)
    before = model_key(model)
    model.createIfcWall(ifcopenshell.guid.new())

    assert reuse.restore(model) is True
    assert model.by_type("IfcWall") == []
    assert model_key(model) != before
