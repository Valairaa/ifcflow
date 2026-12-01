# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Map Values: an if -> then table like IFS in Excel."""

from __future__ import annotations

import json

import pytest

from ifcwizard import web
from ifcwizard.nodes.mapping import MapValues, fits

TABLE = [
    {"if": "EI30", "then": "orange"},
    {"if": "> 90", "then": "blue"},
    {"if": "EI*", "then": "grey"},
    {"if": "*", "then": "red"},
]


@pytest.mark.parametrize(
    ("value", "expected"),
    [("EI30", "orange"), ("ei30", "orange"), (120, "blue"), ("EI90", "grey"), ("REI", "red")],
)
def test_first_fitting_row_wins(value, expected):
    assert MapValues("m").run(value=value, table=TABLE)["result"] == expected


def test_no_row_fits_gives_otherwise():
    out = MapValues("m").run(value="x", table=[{"Wenn": "a", "Dann": 1}], otherwise=0)
    assert out == {"result": 0, "matched": False}


def test_rows_from_excel_use_the_first_two_columns():
    rows = [{"Code": "C2.1", "Bezeichnung": "Aussenwand"}]
    assert MapValues("m").run(value="C2.1", table=rows)["result"] == "Aussenwand"


def test_fits_rules():
    assert fits(5, "<= 5") and fits("3,5", "> 3") and not fits(None, "> 3")
    assert fits(None, "sonst") and fits("x", None)
    assert fits(True, "wahr") and fits(False, "falsch") and fits(2.5, "2,5")


def test_works_per_item_in_a_graph():
    graph = {
        "format_version": 1,
        "nodes": [
            {"id": "v", "type": "params.panel", "values": {"data": ["EI30", "EI60", 100]}},
            {"id": "m", "type": "data.map_values", "values": {"table": TABLE}},
        ],
        "edges": [{"source": "v", "source_port": "data", "target": "m", "target_port": "value"}],
    }
    web.init()
    result = json.loads(web.run(json.dumps(graph)))["results"]["m"]
    assert result["outputs"]["result"] == ["orange", "grey", "blue"]
