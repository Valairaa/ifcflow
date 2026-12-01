# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Conditions as sentences ("Filter Elements")."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from ifcwizard.condition import ConditionError, compare, matches, parse
from ifcwizard.core.registry import registry
from ifcwizard.nodes import load_builtin_nodes

load_builtin_nodes(include_generated=False, include_plugins=False)
_spec = importlib.util.spec_from_file_location(
    "sample", Path(__file__).parent.parent / "tools" / "make_sample_model.py"
)
sample = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sample)


def names(condition: str, schema: str = "IFC4") -> list[str]:
    model = sample.build(schema)
    walls = model.by_type("IfcWall")
    out = registry.get("ifc.filter")("f").run(elements=walls, condition=condition)
    return sorted(w.Name for w in out["kept"])


@pytest.mark.parametrize("schema", ["IFC2X3", "IFC4", "IFC4X3"])
def test_german_sentence(schema):
    assert names("IsExternal = wahr und Name enthält north", schema) == ["Wall North"]


def test_english_french_and_brackets():
    assert names("not IsExternal") == ["Wall Inside"]
    assert names('(Name = "Wall East" ou Name = "Wall West") et IsExternal') == [
        "Wall East",
        "Wall West",
    ]
    assert names("Pset_WallCommon.IsExternal = false") == ["Wall Inside"]
    assert names("Klasse = IfcWall und Geschoss = EG") == names("IfcClass = ifcwall")


def test_quantities_are_measured_when_missing():
    # sample walls: 0.3 m (outer) or 0.15 m (inner) thick, 3 m high
    assert names("Volumen > 8") == ["Wall North", "Wall South"]  # 10 m x 3 m x 0.3 m = 9 m³
    assert names("Höhe >= 3 und Breite < 0.2") == ["Wall Inside"]


def test_empty_and_text_operators():
    assert names("FireRating ist leer") == names("IfcClass = IfcWall")
    assert names('Name beginnt mit "wall s"') == ["Wall South"]
    assert names("Name endet mit East") == ["Wall East"]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "empty"),
        ("Name =", "value is missing"),
        ("(IsExternal und Name = A", r"'\)' is missing"),
        ("Name = A B", "did not expect 'B'"),
    ],
)
def test_mistakes_are_explained(text, message):
    with pytest.raises(ConditionError, match=message):
        parse(text)


def test_compare_rules():
    assert compare(None, "!=", "x") and not compare(None, "=", "x")
    assert compare("3,5", ">", 3) and compare(".T.", "=", True)
    assert compare("EI60", "=", "ei60")
    assert not compare("EI90", ">", 90)  # text vs number: no order


def test_matches_helper():
    model = sample.build("IFC4")
    wall = next(w for w in model.by_type("IfcWall") if w.Name == "Wall Inside")
    assert matches(wall, "Name = 'Wall Inside'")
