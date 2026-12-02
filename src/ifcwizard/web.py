# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Bridge for running IFC Wizard inside the browser (Pyodide / WebAssembly).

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

from ifcwizard.core.engine import Engine, GraphError
from ifcwizard.core.graph import Graph
from ifcwizard.core.registry import registry
from ifcwizard.core.types import PortType
from ifcwizard.nodes import load_builtin_nodes
from ifcwizard.scene import (
    NodeOutputs,
    Progress,
    SceneCache,
    collect,
    final_models,
    preview_mesh,
)
from ifcwizard.serialize import run_to_json

logger = logging.getLogger(__name__)

# One engine per browser tab: its cache makes re-runs after small edits fast.
_engine: Engine | None = None
# What the last run produced, for the 3D view (see scene.py).
_scene_cache = SceneCache()
_outputs: dict[str, NodeOutputs] = {}
_model_inputs: dict[str, list[str]] = {}
# "Show this stage in 3D": the models as they were right after one node.
_snapshot_cache = SceneCache()
_snapshot: dict[str, Any] = {"node": None, "models": []}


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


def run(graph_json: str, view_node: str | None = None) -> str:
    """Run a graph given as JSON text. Returns ``{"results": ...}`` or ``{"error": ...}``.

    ``view_node``: the 3D view shows the models as they are right after this
    node (a stage of the work), not the final state. They are tessellated at
    that moment, before later nodes change the model.
    """
    if _engine is None:
        init()
    assert _engine is not None
    try:
        graph = Graph.from_dict(json.loads(graph_json))
        outputs: dict[str, NodeOutputs] = {}
        snapshot: dict[str, Any] = {"node": None, "models": []}

        def remember(node_id: str, result: Any) -> None:
            found = NodeOutputs()
            for value in result.outputs.values():
                collect(value, found)
            outputs[node_id] = found
            if node_id == view_node:
                snapshot["node"] = node_id
                snapshot["models"] = [_snapshot_cache.model(f) for f in found.files]

        results = run_to_json(_engine, graph, on_result=remember)
    except (GraphError, KeyError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
    _outputs.clear()
    _outputs.update(outputs)
    _snapshot.update(snapshot)
    _snapshot_cache.forget_except({m.key for m in snapshot["models"]})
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


def scene(known: list[str] | None = None, progress: Progress | None = None) -> dict[str, Any]:
    """The 3D scene of the last run: models (as triangle buffers) and shapes.

    ``known`` lists "key:version" of models the 3D view already has; those
    are sent without their (big) buffers. Buffers are bytes; the web worker
    passes them to the browser as typed arrays. ``progress(done, total)``
    reports the elements while a model is computed (big models take a while).
    """
    known_set = set(known or [])
    stage = _snapshot["node"]
    if stage is not None:  # a stage of the work, see run(view_node=...)
        meshes, prefix = _snapshot["models"], f"stage-{stage}"
    else:
        meshes = [_scene_cache.model(f, progress) for f in final_models(_outputs, _model_inputs)]
        prefix = "final"
        _scene_cache.forget_except({m.key for m in meshes})
    models = []
    for mesh in meshes:
        # the stage is part of the version: the same model looks different at each stage
        version = f"{prefix}:{mesh.key}:{len(mesh.elements)}:{len(mesh.indices)}"
        if version in known_set:
            models.append({"key": mesh.key, "version": version, "unchanged": True})
        else:
            models.append({**mesh.to_dict(), "version": version})
    shown = [stage] if stage is not None else list(_outputs)
    previews = [
        {"node": node_id, **preview_mesh(mesh)}
        for node_id in shown
        for mesh in _outputs.get(node_id, NodeOutputs()).meshes
    ]
    return {"models": models, "previews": previews, "stage": stage}


def element_info(model: str, element_id: int) -> str:
    """Details of an element picked in the 3D view (JSON): attributes, storey, psets."""
    import ifcopenshell.util.element

    from ifcwizard.scene import model_key
    from ifcwizard.serialize import to_json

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
