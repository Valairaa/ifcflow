# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Tests for the JSON bridge used by the browser (Pyodide) engine."""

from __future__ import annotations

import json
from pathlib import Path

from ifcwizard import web

EXAMPLE = Path(__file__).parent.parent / "examples" / "create_walls.json"


def test_init_returns_node_specs():
    specs = json.loads(web.init())
    assert any(s["type_id"] == "ifc.select" for s in specs)


def test_run_returns_results_as_json():
    answer = json.loads(web.run(EXAMPLE.read_text()))
    assert answer["results"]["panel"]["outputs"]["data"] == [True, False, True]


def test_run_reports_each_node_before_it_runs():
    """The editor shows which step a long run is busy with."""
    started: list[str] = []
    answer = json.loads(web.run(EXAMPLE.read_text(), on_start=started.append))
    assert started and set(started) == set(answer["results"])
    assert started.index("panel") == len(started) - 1  # the panel waits for the others


def test_invalid_graph_returns_error_instead_of_raising():
    answer = json.loads(web.run(json.dumps({"nodes": [{"id": "a", "type": "nope"}]})))
    assert "nope" in answer["error"]


def test_scripts_can_be_switched_off():
    """Host setting: the engine refuses Python Script nodes, the rest still runs."""
    import json

    from ifcwizard import web

    specs = json.loads(web.init(allow_scripts=False))
    assert next(s for s in specs if s["type_id"] == "script.python")["blocked"] is True
    graph = {
        "format_version": 1,
        "nodes": [
            {"id": "n", "type": "params.number", "values": {"value": 2}},
            {"id": "s", "type": "script.python", "values": {"code": 'result = "ran"'}},
        ],
        "edges": [{"source": "n", "source_port": "value", "target": "s", "target_port": "x"}],
    }
    results = json.loads(web.run(json.dumps(graph)))["results"]
    assert results["n"]["status"] == "ok"
    assert results["s"]["status"] == "error" and "switched off" in results["s"]["error"]

    web.init(allow_scripts=True)  # default for local use
    results = json.loads(web.run(json.dumps(graph)))["results"]
    assert results["s"]["status"] == "ok" and results["s"]["outputs"]["result"] == "ran"
