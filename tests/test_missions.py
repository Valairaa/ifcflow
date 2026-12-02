# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""recipes/missions.json: every mission of the learning landscape can be solved."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from ifcwizard import web
from ifcwizard.core.registry import registry
from ifcwizard.nodes import load_builtin_nodes

ROOT = Path(__file__).parent.parent
DATA = json.loads((ROOT / "recipes" / "missions.json").read_text("utf-8"))
MISSIONS = DATA["missions"]
LANGUAGES = {"de", "en", "fr"}


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    shutil.copy(ROOT / "examples" / "sample_building.ifc", tmp_path / "sample_building.ifc")
    web.init()
    return tmp_path


def run(graph: dict) -> dict:
    payload = {
        "format_version": 1,
        "nodes": [{**n, "position": {"x": 0, "y": 0}, "enabled": True} for n in graph["nodes"]],
        "edges": [
            {"source": a, "source_port": b, "target": c, "target_port": d}
            for a, b, c, d in graph["edges"]
        ],
    }
    answer = json.loads(web.run(json.dumps(payload)))
    assert "error" not in answer, answer
    return answer["results"]


def amount(value) -> float:
    """Like frontend/src/missions.ts: a list counts its items (long ones are shortened)."""
    if isinstance(value, list):
        last = value[-1] if value else None
        more = re.match(r"^… (\d+) more$", last) if isinstance(last, str) else None
        return len(value) - 1 + int(more.group(1)) if more else len(value)
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, int | float):
        return value
    return 1 if value else 0


def solved(check: dict, graph: dict, results: dict) -> bool:
    for node in graph["nodes"]:
        if node["type"] != check["type"] or results[node["id"]]["status"] != "ok":
            continue
        # a value not typed in is the input's default, as in the editor
        defaults = {p.name: p.default for p in registry.get(node["type"]).inputs}
        given = {**defaults, **node.get("values", {})}
        values = {k: str(v if v is not None else "").casefold() for k, v in given.items()}
        wanted = check.get("values", {})
        if any(str(v).casefold() not in values.get(k, "") for k, v in wanted.items()):
            continue
        if amount(results[node["id"]]["outputs"].get(check["port"])) >= check.get("min", 1):
            return True
    return False


def test_landscape_lists_every_mission_once():
    listed = [m for region in DATA["regions"] for m in region["missions"]]
    assert sorted(listed) == sorted(MISSIONS)
    for region in DATA["regions"]:
        assert set(region["title"]) == LANGUAGES == set(region["text"])


@pytest.mark.parametrize("mission_id", sorted(MISSIONS))
def test_mission_texts_and_nodes(mission_id):
    load_builtin_nodes()
    mission = MISSIONS[mission_id]
    for key in ("title", "story", "goal", "hint", "done"):
        assert set(mission[key]) == LANGUAGES, key
    # placeholders in texts: {node.type} -> its name, {port:name} -> an input of the check's node
    for text in (t for key in ("goal", "hint") for t in mission[key].values()):
        for name in re.findall(r"\{([a-z_]+\.[a-z_.]+)\}", text):
            registry.get(name)
        ports = {
            p.name for n in mission["solution"]["nodes"] for p in registry.get(n["type"]).inputs
        }
        for port in re.findall(r"\{port:(\w+)\}", text):
            assert port in ports, port
    for part in ("graph", "solution"):
        for node in mission[part]["nodes"]:
            registry.get(node["type"])  # raises if unknown
    registry.get(mission["check"]["type"])


@pytest.mark.parametrize("mission_id", sorted(MISSIONS))
def test_mission_can_be_solved(mission_id, workspace):
    mission = MISSIONS[mission_id]
    check = mission["check"]
    start = mission["graph"]
    if mission["solution"]["nodes"]:  # a mission with a task: not solved at the start
        assert not solved(check, start, run(start))
    full = {
        "nodes": start["nodes"] + mission["solution"]["nodes"],
        "edges": start["edges"] + mission["solution"]["edges"],
    }
    assert solved(check, full, run(full)), mission_id
