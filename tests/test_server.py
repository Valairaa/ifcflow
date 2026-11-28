# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""Tests for the HTTP API used by the editor."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from ifcflow.server.app import app  # noqa: E402

client = TestClient(app)


def test_nodes_endpoint_lists_ports_with_colors():
    nodes = {n["type_id"]: n for n in client.get("/api/nodes").json()}
    assert "ifc.select" in nodes
    assert nodes["ifc.select"]["inputs"][0]["color"].startswith("#")


def test_run_endpoint_returns_json_results(small_model):
    graph = {
        "nodes": [
            {"id": "load", "type": "ifc.load", "values": {"path": str(small_model)}},
            {"id": "sel", "type": "ifc.select", "values": {"query": "IfcWall"}},
        ],
        "edges": [
            {"source": "load", "source_port": "file", "target": "sel", "target_port": "file"}
        ],
    }
    data = client.post("/api/run", json=graph).json()["results"]
    assert data["sel"]["status"] == "ok"
    first = data["sel"]["outputs"]["elements"][0]
    assert first["kind"] == "element" and first["ifc_class"] == "IfcWall"


def test_invalid_graph_gives_400():
    response = client.post("/api/run", json={"nodes": [{"id": "x", "type": "does.not.exist"}]})
    assert response.status_code == 400
