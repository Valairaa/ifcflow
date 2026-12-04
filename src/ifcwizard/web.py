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
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import Any

import ifcopenshell

from ifcwizard.core.engine import Engine, GraphError
from ifcwizard.core.graph import Graph
from ifcwizard.core.registry import registry
from ifcwizard.core.types import PortType
from ifcwizard.nodes import load_builtin_nodes
from ifcwizard.sample import extract
from ifcwizard.scene import (
    ModelMesh,
    NodeOutputs,
    Origin,
    Progress,
    SceneCache,
    collect,
    element_table,
    final_models,
    model_key,
    model_origin,
    preview_mesh,
    tessellate,
)
from ifcwizard.serialize import run_to_json
from ifcwizard.sources import geometry_fingerprint, ifc_bytes, source_file
from ifcwizard.workspace import resolve

logger = logging.getLogger(__name__)

# One engine per browser tab: its cache makes re-runs after small edits fast.
_engine: Engine | None = None


@dataclass
class _Frozen:
    """A model as it was right after one node ("show this stage in 3D")."""

    key: str
    schema: str
    fingerprint: tuple[int, ...]
    origin: Origin
    file_name: str | None  # unchanged since loaded: the workspace file has the IFC text
    text: bytes | None  # else the IFC text at that moment (later nodes may change the model)
    elements: list[dict[str, Any]]
    meshes: dict[Origin, ModelMesh] = field(default_factory=dict)  # exact 3D, made on demand

    @classmethod
    def of(cls, file: ifcopenshell.file) -> _Frozen:
        path = source_file(file)
        return cls(
            key=model_key(file),
            schema=file.schema,
            fingerprint=geometry_fingerprint(file),
            origin=model_origin(file),
            file_name=path.name if path is not None else None,
            text=None if path is not None else ifc_bytes(file),
            elements=element_table(file),
        )

    def ifc_text(self) -> bytes:
        if self.text is not None:
            return self.text
        assert self.file_name is not None
        return resolve(self.file_name).read_bytes()

    def mesh(self, origin: Origin, progress: Progress | None) -> ModelMesh:
        if origin not in self.meshes:
            copy = ifcopenshell.file.from_string(self.ifc_text().decode("utf-8"))
            self.meshes = {origin: tessellate(copy, progress, origin, key=self.key)}
        return self.meshes[origin]


# What the last run produced, for the 3D view (see scene.py).
_scene_cache = SceneCache()
_outputs: dict[str, NodeOutputs] = {}
_model_inputs: dict[str, list[str]] = {}
# "Show this stage in 3D": the models as they were right after one node.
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


def run(
    graph_json: str,
    view_node: str | None = None,
    on_start: Callable[[str], None] | None = None,
) -> str:
    """Run a graph given as JSON text. Returns ``{"results": ...}`` or ``{"error": ...}``.

    ``on_start(node_id)``: called before each node (the editor shows the running step).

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
            if node_id == view_node:  # frozen now: later nodes may change the models
                snapshot["node"] = node_id
                snapshot["models"] = [_Frozen.of(f) for f in found.files]

        results = run_to_json(_engine, graph, on_result=remember, on_start=on_start)
    except (GraphError, KeyError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
    _outputs.clear()
    _outputs.update(outputs)
    _snapshot.update(snapshot)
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


def scene(
    known: list[str] | None = None,
    progress: Progress | None = None,
    sources: bool = False,
    file_origins: dict[str, list[float]] | None = None,
) -> dict[str, Any]:
    """The 3D scene of the last run: models and the shapes of geometry outputs.

    ``sources=True``: models come with their element table and either the name
    of the workspace file they were loaded from (``"source_file"``, geometry
    unchanged since) or their IFC text (``"source"``); the browser computes the
    triangles with IFClite (fast), for a file already while Python opens it. Otherwise
    IfcOpenShell computes them here (exact, slower): triangle buffers as bytes,
    which the web worker passes to the browser as typed arrays.

    ``known`` lists the versions the 3D view already has; those are sent
    without their (big) data. ``progress(done, total)`` reports the elements
    while IfcOpenShell computes a model. All coordinates are minus ``origin``
    (see scene.model_origin), so models in national coordinates stay exact.
    ``file_origins``: the origins the browser already used for files it shows
    (before Python opened them); the first model keeps its file's origin, so
    the view doesn't jump.
    """
    known_set = set(known or [])
    stage = _snapshot["node"]
    frozen: list[_Frozen] = _snapshot["models"] if stage is not None else []
    live = [] if stage is not None else final_models(_outputs, _model_inputs)
    # once per model (counting entities takes a moment for big models)
    fingerprints = {id(f): geometry_fingerprint(f) for f in live}
    paths = {id(f): source_file(f, fingerprints[id(f)]) for f in live}
    names = {key: path.name if path is not None else None for key, path in paths.items()}
    origin = _scene_origin(frozen, live, names, file_origins or {})
    prefix = f"stage-{stage}" if stage is not None else "final"
    way = "lite" if sources else "exact"  # the same model looks a bit different in each

    models = []
    for item in [*frozen, *live]:
        if isinstance(item, _Frozen):
            key, schema, fingerprint = item.key, item.schema, item.fingerprint
        else:
            key, schema, fingerprint = model_key(item), item.schema, fingerprints[id(item)]
        version = f"{prefix}:{way}:{key}:{','.join(map(str, fingerprint))}:{origin}"
        if version in known_set:
            models.append({"key": key, "version": version, "unchanged": True})
        elif sources:
            # unchanged since loaded: only the file name (the browser's 3D engine has the file)
            if isinstance(item, _Frozen):
                name, text, elements = item.file_name, item.text, item.elements
            else:
                name = names[id(item)]
                text = None if name is not None else item.to_string().encode("utf-8")
                elements = element_table(item)
            model = {"key": key, "version": version, "schema": schema, "elements": elements}
            model.update({"source_file": name} if name is not None else {"source": text})
            models.append(model)
        else:
            if isinstance(item, _Frozen):
                mesh = item.mesh(origin, progress)
            else:
                mesh = _scene_cache.model(item, progress, origin)
            models.append({**mesh.to_dict(), "version": version})
    if stage is None:
        _scene_cache.forget_except({model_key(f) for f in live})
    shown = [stage] if stage is not None else list(_outputs)
    previews = [
        {"node": node_id, **preview_mesh(mesh, origin)}
        for node_id in shown
        for mesh in _outputs.get(node_id, NodeOutputs()).meshes
    ]
    return {"models": models, "previews": previews, "stage": stage, "origin": list(origin)}


def _scene_origin(
    frozen: list[_Frozen],
    live: list[ifcopenshell.file],
    names: dict[int, str | None],
    file_origins: dict[str, list[float]],
) -> Origin:
    """One origin for the whole scene: that of its first model."""
    if frozen:
        name, fallback = frozen[0].file_name, frozen[0].origin
    elif live:
        name, fallback = names[id(live[0])], None
    else:
        return (0.0, 0.0, 0.0)
    if name in file_origins:
        x, y, z = file_origins[name]
        return (float(x), float(y), float(z))
    return fallback if fallback is not None else model_origin(live[0])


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


SAMPLE_SUFFIX = ".sample.ifc"
# The model the last sample was taken from: a new box needs no new opening
# (ZEGA: 17 s). One model only, it is big.
_sample_source: dict[str, Any] = {}


def sample(path: str, ids_json: str) -> str:
    """Write the elements ``ids_json`` (express ids) of the model ``path`` as a sample.

    Returns ``{"path": the sample's file, "elements": how many}`` (JSON); the
    editor runs the graph on it instead of ``path`` (see ifcwizard/sample.py).
    """
    source = resolve(path)
    stat = source.stat()
    stamp = (str(source), stat.st_mtime_ns, stat.st_size)
    if _sample_source.get("stamp") != stamp:
        _sample_source.clear()  # free the last model before opening the next one
        _sample_source.update(stamp=stamp, model=ifcopenshell.open(str(source)))
    model = _sample_source["model"]
    ids = {i for i in json.loads(ids_json) if isinstance(i, int)}
    part = extract(model, [i for i in ids if _exists(model, i)])
    name = str(PurePath(path).with_name(source.stem + SAMPLE_SUFFIX))
    part.write(str(resolve(name)))
    elements = [e for e in part.by_type("IfcElement") if not e.is_a("IfcFeatureElement")]
    return json.dumps({"path": name, "elements": len(elements)})


def _exists(model: ifcopenshell.file, element_id: int) -> bool:
    try:
        model.by_id(element_id)
    except RuntimeError:
        return False
    return True
