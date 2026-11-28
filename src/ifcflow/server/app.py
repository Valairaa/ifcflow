# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""HTTP API for the editor (FastAPI).

Endpoints:
    GET  /api/health  -> {"ok": true, "version": ...}
    GET  /api/nodes   -> list of all node types (ports, colours, categories)
    POST /api/run     -> run a graph, returns a result per node

Start it with ``ifcflow serve`` (listens on 127.0.0.1:8000). The frontend dev
server (Vite) forwards /api requests here (see frontend/vite.config.ts).

Later the same engine can run inside the browser with Pyodide; then this
server is not needed anymore (see docs/ARCHITECTURE.md).
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ifcflow import __version__
from ifcflow.core.engine import Engine, GraphError
from ifcflow.core.graph import Graph
from ifcflow.core.registry import registry
from ifcflow.nodes import load_builtin_nodes
from ifcflow.serialize import result_to_json

load_builtin_nodes()

app = FastAPI(title="IfcFlow", version=__version__)
# Allow the Vite dev server (another port on localhost) to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)

# One engine for the whole session -> its cache makes re-runs fast.
engine = Engine(registry)


@app.get("/api/health")
def health() -> dict[str, Any]:
    """Simple check that the server runs."""
    return {"ok": True, "version": __version__, "node_count": len(registry)}


@app.get("/api/nodes")
def list_nodes() -> list[dict[str, Any]]:
    """All node types the editor can offer."""
    return registry.specs()


@app.post("/api/run")
def run_graph(payload: dict[str, Any]) -> dict[str, Any]:
    """Run a graph (same JSON as the saved files) and return results per node."""
    try:
        graph = Graph.from_dict(payload)
        results = engine.run(graph)
    except (GraphError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"results": {node_id: result_to_json(r) for node_id, r in results.items()}}
