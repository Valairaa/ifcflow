# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Colours in the 3D view: Color and Color by Property."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from ifcwizard import mesh
from ifcwizard.colors import to_hex
from ifcwizard.core.registry import registry
from ifcwizard.nodes import load_builtin_nodes
from ifcwizard.scene import model_key
from ifcwizard.serialize import to_json

load_builtin_nodes(include_generated=False, include_plugins=False)
_spec = importlib.util.spec_from_file_location(
    "sample", Path(__file__).parent.parent / "tools" / "make_sample_model.py"
)
sample = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sample)


def run(type_id, **inputs):
    return registry.get(type_id)("n").run(**inputs)


@pytest.fixture
def walls():
    return sample.build("IFC4").by_type("IfcWall")


def test_color_names():
    assert to_hex("Rot") == to_hex("red") == "#ff3b30"
    assert to_hex("#F90") == "#ff9900" and to_hex("nope") is None


def test_color_by_text_gives_one_colour_per_value(walls):
    out = run("view.color_by", elements=walls, property="IsExternal")
    legend = {row["label"]: row["count"] for row in out["legend"]}
    assert legend == {"false": 1, "true": 4}
    colors = out["coloring"].elements[model_key(walls[0].file)]
    assert len(colors) == 5 and len(set(colors.values())) == 2


def test_color_by_number_gives_a_scale(walls):
    out = run("view.color_by", elements=walls, property="Volumen")
    assert len(out["legend"]) == 5  # five steps from low to high
    assert sum(row["count"] for row in out["legend"]) == 5
    assert out["legend"][0]["color"] == "#007aff" and out["legend"][-1]["color"] == "#ff3b30"


def test_color_by_own_table(walls):
    table = [{"if": "wahr", "then": "rot"}, {"if": "*", "then": "grün"}]
    out = run("view.color_by", elements=walls, property="IsExternal", colors=table)
    assert [(r["color"], r["count"]) for r in out["legend"]] == [("#ff3b30", 4), ("#34c759", 1)]


def test_color_elements_and_shapes(walls):
    box = mesh.box(0, 0, 0, 1, 1, 1)
    out = run("view.color", items=[walls[0], box], color="blau", label="Check")
    assert out["geometry"][0].color == "#007aff"
    data = to_json(out["coloring"])
    assert data["kind"] == "coloring" and data["legend"][0]["count"] == 2
    with pytest.raises(ValueError, match="Unknown colour"):
        run("view.color", items=[walls[0]], color="sparkly")


def test_legend_numbers_are_readable():
    from ifcwizard.nodes.view import _number

    assert [_number(v) for v in (1020.4, 3.75, 2.0, 0.125)] == ["1020", "3.75", "2", "0.125"]
