# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""recipes/guide.json: next steps and sentences of guided building (docs/GUIDED_BUILDING.md)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ifcwizard.core.registry import registry
from ifcwizard.core.types import is_compatible
from ifcwizard.nodes import load_builtin_nodes

GUIDE = json.loads((Path(__file__).parent.parent / "recipes" / "guide.json").read_text("utf-8"))
STEPS = GUIDE["steps"]
LANGUAGES = ("de", "en", "fr")


@pytest.fixture(scope="module", autouse=True)
def nodes():
    load_builtin_nodes()


def best_wire(source, target, from_port=None, to_port=None):
    """Like frontend/src/guide.ts: an exact type match beats a loose one, else the first."""
    best = None
    for out in source.outputs:
        if from_port and out.name != from_port:
            continue
        for inp in target.inputs:
            if to_port and inp.name != to_port:
                continue
            if not is_compatible(out.type, inp.type):
                continue
            score = 2 if out.type == inp.type else 1
            if best is None or score > best[0]:
                best = (score, out.name, inp.name)
    return best


@pytest.mark.parametrize("type_id", sorted(STEPS))
def test_every_next_step_can_be_wired(type_id):
    source = registry.get(type_id)
    for step in STEPS[type_id]["next"]:
        spec = step if isinstance(step, dict) else {"type": step}
        target = registry.get(spec["type"])
        wire = best_wire(source, target, spec.get("from"), spec.get("to"))
        assert wire, f"{type_id} -> {spec}: no output fits an input"
        assert wire[1] in {p.name for p in source.outputs}


@pytest.mark.parametrize("type_id", sorted(STEPS))
def test_sentences_name_real_inputs(type_id):
    say = STEPS[type_id]["say"]
    assert set(say) == set(LANGUAGES)
    inputs = {p.name for p in registry.get(type_id).inputs}
    for text in say.values():
        assert set(re.findall(r"\{(\w+)\}", text)) <= inputs, text


def test_every_next_step_has_a_sentence():
    targets = {
        (s if isinstance(s, str) else s["type"]) for step in STEPS.values() for s in step["next"]
    }
    assert targets <= set(STEPS), targets - set(STEPS)


def preset(values: dict, given: dict) -> dict:
    """Like frontend/src/guide.ts (presetValues): {port} = the source node's input."""

    def fill(value):
        if isinstance(value, list):
            return [fill(v) for v in value]
        return re.sub(r"\{(\w+)\}", lambda m: str(given.get(m.group(1), "")), value)

    return {port: fill(value) for port, value in values.items()}


@pytest.mark.parametrize("type_id", sorted(STEPS))
def test_preset_values_name_real_inputs(type_id):
    source_inputs = {p.name for p in registry.get(type_id).inputs}
    for step in STEPS[type_id]["next"]:
        if isinstance(step, str) or "values" not in step:
            continue
        target_inputs = {p.name for p in registry.get(step["type"]).inputs}
        assert set(step["values"]) <= target_inputs, step
        assert set(re.findall(r"\{(\w+)\}", json.dumps(step["values"]))) <= source_inputs, step


def test_table_after_set_property_shows_the_property(small_model):
    """The logic a user expects: 'write a value, then make a table' lists that value."""
    from ifcwizard.core import Edge, Engine, Graph, NodeInstance

    written = {"pset": "Pset_WallCommon", "property": "FireRating", "value": "EI60"}
    step = next(
        s
        for s in STEPS["ifc.set_property"]["next"]
        if isinstance(s, dict) and s["type"] == "data.elements_to_table"
    )
    graph = Graph(
        nodes=[
            NodeInstance("load", "ifc.load", values={"path": str(small_model)}),
            NodeInstance("walls", "ifc.select", values={"query": "IfcWall"}),
            NodeInstance("set", "ifc.set_property", values=written),
            NodeInstance("table", "data.elements_to_table", values=preset(step["values"], written)),
        ],
        edges=[
            Edge("load", "file", "walls", "file"),
            Edge("load", "file", "set", "file"),
            Edge("walls", "elements", "set", "elements"),
            Edge("set", "elements", "table", "elements"),
        ],
    )
    rows = Engine().run(graph)["table"].outputs["rows"]
    assert [r["Pset_WallCommon.FireRating"] for r in rows] == ["EI60", "EI60"]
