# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""Bridge for running IfcFlow inside the browser (Pyodide / WebAssembly).

The editor's web worker (frontend/src/engine/pyodide.worker.ts) calls these
functions. Everything is exchanged as JSON text, so no Python objects have to
cross into JavaScript.

All computation happens on the user's computer. The website that hosts the
editor only serves static files, so the server needs no CPU or memory per
user. This keeps hosting costs (e.g. for bimvibe) close to zero.
"""

from __future__ import annotations

import json
import logging

from ifcflow.core.engine import Engine, GraphError
from ifcflow.core.graph import Graph
from ifcflow.core.registry import registry
from ifcflow.nodes import load_builtin_nodes
from ifcflow.serialize import result_to_json

logger = logging.getLogger(__name__)

# One engine per browser tab: its cache makes re-runs after small edits fast.
_engine: Engine | None = None


def init() -> str:
    """Load all nodes and return their specs as JSON (called once at start)."""
    global _engine
    load_builtin_nodes()
    _engine = Engine(registry)
    return json.dumps(registry.specs())


def run(graph_json: str) -> str:
    """Run a graph given as JSON text. Returns ``{"results": ...}`` or ``{"error": ...}``."""
    if _engine is None:
        init()
    assert _engine is not None
    try:
        graph = Graph.from_dict(json.loads(graph_json))
        results = _engine.run(graph)
    except (GraphError, KeyError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
    return json.dumps(
        {"results": {node_id: result_to_json(r) for node_id, r in results.items()}},
        default=str,
    )
