# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""Tests for the JSON bridge used by the browser (Pyodide) engine."""

from __future__ import annotations

import json
from pathlib import Path

from ifcflow import web

EXAMPLE = Path(__file__).parent.parent / "examples" / "create_walls.json"


def test_init_returns_node_specs():
    specs = json.loads(web.init())
    assert any(s["type_id"] == "ifc.select" for s in specs)


def test_run_returns_results_as_json():
    answer = json.loads(web.run(EXAMPLE.read_text()))
    assert answer["results"]["panel"]["outputs"]["data"] == [True, False, True]


def test_invalid_graph_returns_error_instead_of_raising():
    answer = json.loads(web.run(json.dumps({"nodes": [{"id": "a", "type": "nope"}]})))
    assert "nope" in answer["error"]
