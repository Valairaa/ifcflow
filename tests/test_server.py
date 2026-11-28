# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""Tests for the HTTP API used by the editor."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from ifcflow.server.app import app  # noqa: E402

client = TestClient(app, base_url="http://127.0.0.1")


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


def test_file_upload_list_download_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCFLOW_WORKSPACE", str(tmp_path))
    assert client.put("/api/files/rooms.csv", content=b"Name;Area\nA;12\n").status_code == 200
    assert client.get("/api/files").json() == [{"name": "rooms.csv", "size": 15}]
    assert client.get("/api/files/rooms.csv").content.startswith(b"Name")
    client.delete("/api/files/rooms.csv")
    assert client.get("/api/files").json() == []


def test_file_names_cannot_leave_the_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCFLOW_WORKSPACE", str(tmp_path))
    assert client.put("/api/files/..%5Csecret.txt", content=b"x").status_code == 400
    assert client.get("/api/files/..").status_code in (400, 404)


def test_requests_for_foreign_hosts_are_rejected():
    """Protection against DNS rebinding (a website pretending to be localhost)."""
    response = client.get("/api/health", headers={"Host": "evil.example"})
    assert response.status_code == 400
