# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Frames around node groups are kept when a graph is loaded and saved."""

from __future__ import annotations

from ifcwizard.core.graph import Graph

FRAME = {
    "id": "f1",
    "title": "Walls",
    "color": "#007aff",
    "x": 0,
    "y": 0,
    "width": 300,
    "height": 200,
}


def test_frames_round_trip(tmp_path):
    graph = Graph.from_dict({"format_version": 1, "nodes": [], "edges": [], "frames": [FRAME]})
    graph.save(tmp_path / "g.json")
    assert Graph.load(tmp_path / "g.json").frames == [FRAME]


def test_graphs_without_frames_stay_unchanged():
    assert "frames" not in Graph.from_dict({"nodes": [], "edges": []}).to_dict()
