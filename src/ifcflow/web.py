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
from typing import Any

from ifcflow.core.engine import Engine, GraphError
from ifcflow.core.graph import Graph
from ifcflow.core.registry import registry
from ifcflow.core.types import PortType
from ifcflow.nodes import load_builtin_nodes
from ifcflow.scene import NodeOutputs, SceneCache, collect, final_models, preview_mesh
from ifcflow.serialize import run_to_json

logger = logging.getLogger(__name__)

# One engine per browser tab: its cache makes re-runs after small edits fast.
_engine: Engine | None = None
# What the last run produced, for the 3D view (see scene.py).
_scene_cache = SceneCache()
_outputs: dict[str, NodeOutputs] = {}
_model_inputs: dict[str, list[str]] = {}


def init(allow_scripts: bool = True) -> str:
    """Load all nodes and return their specs as JSON (called once at start).

    ``allow_scripts=False`` refuses Python Script nodes (host setting, e.g. bimvibe).
    Their specs are still sent with ``"blocked": true``, so the editor can show
    such nodes from loaded graphs and explain why they don't run.
    """
    global _engine
    load_builtin_nodes()
    _engine = Engine(registry, allow_code=allow_scripts)
    specs = registry.specs()
    for spec in specs:
        spec["blocked"] = bool(spec.get("runs_code")) and not allow_scripts
    return json.dumps(specs)


def run(graph_json: str) -> str:
    """Run a graph given as JSON text. Returns ``{"results": ...}`` or ``{"error": ...}``."""
    if _engine is None:
        init()
    assert _engine is not None
    try:
        graph = Graph.from_dict(json.loads(graph_json))
        outputs: dict[str, NodeOutputs] = {}

        def remember(node_id: str, result: Any) -> None:
            found = NodeOutputs()
            for value in result.outputs.values():
                collect(value, found)
            outputs[node_id] = found

        results = run_to_json(_engine, graph, on_result=remember)
    except (GraphError, KeyError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
    _outputs.clear()
    _outputs.update(outputs)
    _model_inputs.clear()
    _model_inputs.update(_model_wires(graph))
    return json.dumps({"results": results}, default=str)


def _model_wires(graph: Graph) -> dict[str, list[str]]:
    """For each node: the nodes it gets a model from (wires into ifc_file inputs)."""
    wires: dict[str, list[str]] = {}
    for edge in graph.edges:
        try:
            node_cls = registry.get(graph.node(edge.target).type)
        except KeyError:
            continue
        port = next((p for p in node_cls.inputs if p.name == edge.target_port), None)
        if port is not None and port.type == PortType.IFC_FILE:
            wires.setdefault(edge.target, []).append(edge.source)
    return wires


def scene(known: list[str] | None = None) -> dict[str, Any]:
    """The 3D scene of the last run: models (as triangle buffers) and shapes.

    ``known`` lists "key:version" of models the 3D view already has; those
    are sent without their (big) buffers. Buffers are bytes; the web worker
    passes them to the browser as typed arrays.
    """
    known_set = set(known or [])
    models = []
    for file in final_models(_outputs, _model_inputs):
        mesh = _scene_cache.model(file)
        version = f"{mesh.key}:{len(mesh.elements)}:{len(mesh.indices)}"
        if version in known_set:
            models.append({"key": mesh.key, "version": version, "unchanged": True})
        else:
            models.append({**mesh.to_dict(), "version": version})
    _scene_cache.forget_except({m["key"] for m in models})
    previews = [
        {"node": node_id, **preview_mesh(mesh)}
        for node_id, found in _outputs.items()
        for mesh in found.meshes
    ]
    return {"models": models, "previews": previews}


def element_info(model: str, element_id: int) -> str:
    """Details of an element picked in the 3D view (JSON): attributes, storey, psets."""
    import ifcopenshell.util.element

    from ifcflow.scene import model_key
    from ifcflow.serialize import to_json

    file = next((f for f in final_models(_outputs, _model_inputs) if model_key(f) == model), None)
    if file is None:
        return json.dumps({"error": "The model is no longer in the graph"})
    try:
        element = file.by_id(int(element_id))
    except RuntimeError:
        return json.dumps({"error": f"Element #{element_id} does not exist"})
    container = ifcopenshell.util.element.get_container(element)
    element_type = ifcopenshell.util.element.get_type(element)
    info = {
        "id": element.id(),
        "ifc_class": element.is_a(),
        "global_id": getattr(element, "GlobalId", None),
        "name": getattr(element, "Name", None),
        "description": getattr(element, "Description", None),
        "type": element_type.Name if element_type else None,
        "container": container.Name if container else None,
        "materials": [
            m.Name for m in ifcopenshell.util.element.get_materials(element) if hasattr(m, "Name")
        ],
        "psets": to_json(ifcopenshell.util.element.get_psets(element)),
    }
    return json.dumps(info, default=str)
