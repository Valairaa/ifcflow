# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Tests for the HTTP API used by the editor."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from ifcwizard.server.app import app  # noqa: E402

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
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    assert client.put("/api/files/rooms.csv", content=b"Name;Area\nA;12\n").status_code == 200
    assert client.get("/api/files").json() == [{"name": "rooms.csv", "size": 15}]
    assert client.get("/api/files/rooms.csv").content.startswith(b"Name")
    client.delete("/api/files/rooms.csv")
    assert client.get("/api/files").json() == []


def test_file_names_cannot_leave_the_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    assert client.put("/api/files/..%5Csecret.txt", content=b"x").status_code == 400
    assert client.get("/api/files/..").status_code in (400, 404)


def test_requests_for_foreign_hosts_are_rejected():
    """Protection against DNS rebinding (a website pretending to be localhost)."""
    response = client.get("/api/health", headers={"Host": "evil.example"})
    assert response.status_code == 400


def test_cli_no_scripts_refuses_script_nodes(tmp_path):
    from ifcwizard.cli import main

    graph = tmp_path / "g.json"
    graph.write_text(
        '{"format_version": 1, "edges": [], "nodes": ['
        '{"id": "s", "type": "script.python", "values": {"code": "result = 1"}}]}'
    )
    assert main(["run", str(graph), "-o", str(tmp_path / "out.json")]) == 0
    assert main(["run", str(graph), "--no-scripts", "-o", str(tmp_path / "out.json")]) == 1
    assert "switched off" in (tmp_path / "out.json").read_text()
