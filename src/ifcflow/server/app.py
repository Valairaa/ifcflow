# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""HTTP API for the editor (FastAPI).

Endpoints:
    GET  /api/health  -> {"ok": true, "version": ...}
    GET  /api/nodes   -> list of all node types (ports, colours, categories)
    POST /api/run     -> run a graph, returns a result per node
    GET  /api/files            -> files in the workspace
    PUT  /api/files/{name}     -> upload (raw bytes in the body)
    GET  /api/files/{name}     -> download
    DELETE /api/files/{name}   -> delete

Start it with ``ifcflow serve`` (listens on 127.0.0.1:8000). The frontend dev
server (Vite) forwards /api requests here (see frontend/vite.config.ts).

This server is OPTIONAL. By default the editor runs the engine inside the
browser (Pyodide). Use the server for development or for very large models
on a strong local machine: open the editor with ``?engine=server``.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse

from ifcflow import __version__
from ifcflow.core.engine import Engine, GraphError
from ifcflow.core.graph import Graph
from ifcflow.core.registry import registry
from ifcflow.nodes import load_builtin_nodes
from ifcflow.serialize import result_to_json
from ifcflow.workspace import safe_name, workspace_dir

load_builtin_nodes()

app = FastAPI(title="IfcFlow", version=__version__)
# SECURITY: only answer requests addressed to this computer. Without this, a
# malicious website could use "DNS rebinding" (its domain suddenly pointing to
# 127.0.0.1) to send graphs with a Python Script node = run code on your PC.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
# Allow the Vite dev server (another port on localhost) to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)

# One engine for the whole session -> its cache makes re-runs fast.
# IFCFLOW_SCRIPTS=off (set by `ifcflow serve --no-scripts`) refuses Python Script nodes.
ALLOW_SCRIPTS = os.environ.get("IFCFLOW_SCRIPTS", "on").lower() != "off"
engine = Engine(registry, allow_code=ALLOW_SCRIPTS)


@app.get("/api/health")
def health() -> dict[str, Any]:
    """Simple check that the server runs."""
    return {"ok": True, "version": __version__, "node_count": len(registry)}


@app.get("/api/nodes")
def list_nodes() -> list[dict[str, Any]]:
    """All node types the editor can offer."""
    specs = registry.specs()
    for spec in specs:
        spec["blocked"] = bool(spec.get("runs_code")) and not ALLOW_SCRIPTS
    return specs


@app.post("/api/run")
def run_graph(payload: dict[str, Any]) -> dict[str, Any]:
    """Run a graph (same JSON as the saved files) and return results per node."""
    try:
        graph = Graph.from_dict(payload)
        results = engine.run(graph)
    except (GraphError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"results": {node_id: result_to_json(r) for node_id, r in results.items()}}


# --- Workspace files (same features as the browser engine) ------------------------


def _file_path(name: str) -> Path:
    try:
        return workspace_dir() / safe_name(name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/files")
def list_files() -> list[dict[str, Any]]:
    """Files in the workspace folder."""
    root = workspace_dir()
    return [
        {"name": p.name, "size": p.stat().st_size}
        for p in sorted(root.iterdir())
        if p.is_file() and not p.name.startswith(".")
    ]


@app.put("/api/files/{name}")
async def upload_file(name: str, request: Request) -> dict[str, Any]:
    """Store the request body as a file in the workspace."""
    path = _file_path(name)
    path.write_bytes(await request.body())
    return {"name": path.name, "size": path.stat().st_size}


@app.get("/api/files/{name}")
def download_file(name: str) -> FileResponse:
    """Send a workspace file."""
    path = _file_path(name)
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"No file '{name}'")
    return FileResponse(path, filename=path.name)


@app.delete("/api/files/{name}")
def delete_file(name: str) -> dict[str, bool]:
    """Delete a workspace file."""
    path = _file_path(name)
    if path.is_file():
        path.unlink()
    return {"ok": True}
