# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The engine executes a graph.

Steps for every run:

1. Sort the nodes so that each node runs after the nodes it depends on
   (topological sort). Loops (cycles) are not allowed.
2. For each node, collect its input values from the wires or from ``values``.
3. If nothing changed since the last run, reuse the cached outputs
   (important for large IFC models). Otherwise call the node.
   Exception: if the graph EDITS a model (Set Property, Create Element, ...),
   every run starts from the model as it was opened, see :func:`fresh_nodes`:
   the last run's edits are taken back (core/reuse.py), or the model is
   opened again.
4. Store the result (outputs or the error message) for the editor.

A failing node does NOT stop the whole graph. Only the nodes that depend on
it are skipped, everything else still runs. The editor shows the error on
the node itself.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from ifcwizard.core.graph import Edge, Graph, NodeInstance
from ifcwizard.core.matching import call_matched
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import NodeRegistry
from ifcwizard.core.registry import registry as default_registry
from ifcwizard.core.reuse import is_edited, limit, models_in, record, restore
from ifcwizard.core.types import Access, PortType
from ifcwizard.workspace import resolve

logger = logging.getLogger(__name__)

Status = Literal["ok", "error", "skipped", "disabled"]


@dataclass
class NodeResult:
    """What happened to one node during a run."""

    status: Status
    outputs: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    duration_ms: float = 0.0
    cached: bool = False  # True if the outputs came from the cache
    # Why the node could not run, for the editor to explain and offer a fix:
    #   {"kind": "missing_input", "port": "file", "type": "ifc_file", "suggest": "ifc.load"}
    #   {"kind": "upstream", "node": "<id of the node it waits for>"}
    hint: dict[str, Any] | None = None


# A node that usually provides data that can't be typed in (offered as "+ Load IFC").
# Text, numbers and vectors have an input field on the node instead.
SUGGESTED_SOURCE: dict[PortType, str] = {
    PortType.IFC_FILE: "ifc.load",
    PortType.ELEMENT: "ifc.select",
    PortType.GEOMETRY: "geom.from_element",
    PortType.DICT: "ifc.get_psets",
}


class MissingInput(ValueError):
    """A required input has neither a wire nor a typed-in value."""

    def __init__(self, port: Port) -> None:
        super().__init__(f"Input '{port.name}' is empty")
        self.port = port


SCRIPTS_OFF = (
    "Python scripts are switched off here (setting of this site). "
    "Use IFC Wizard on your own computer to run scripts."
)


class GraphError(ValueError):
    """The graph itself is invalid (unknown node, loop, bad wire, ...)."""


class Engine:
    """Runs graphs and remembers results between runs (incremental updates)."""

    def __init__(self, registry: NodeRegistry | None = None, *, allow_code: bool = True) -> None:
        """Create an engine.

        Args:
            registry: The node types (normally the global registry).
            allow_code: False = nodes that run user code (Python Script) are
                refused with an error on the node. Used by hosts like bimvibe
                (``?scripts=off``, ``ifcwizard serve --no-scripts``). The check is
                here in the engine, not only in the menu, so a graph from a
                link or file can't get around it.
        """
        self.registry = registry or default_registry
        self.allow_code = allow_code
        # node id -> (fingerprint, outputs) of the last successful run
        self._cache: dict[str, tuple[str, dict[str, Any]]] = {}

    def clear_cache(self) -> None:
        """Forget all cached results (forces a full recompute next time)."""
        self._cache.clear()

    # --- Public API -----------------------------------------------------------

    def run(
        self,
        graph: Graph,
        on_result: Callable[[str, NodeResult], None] | None = None,
        on_start: Callable[[str], None] | None = None,
    ) -> dict[str, NodeResult]:
        """Execute ``graph`` and return a result for every node id.

        ``on_start(node_id)`` is called before each node, so the editor can say
        which step a long run is busy with ("Running «Load IFC»…").

        ``on_result(node_id, result)`` is called right after each node. Use it
        to turn results into JSON: a later node may delete elements from the
        model (e.g. "Remove Elements"), and reading a deleted element crashes
        IfcOpenShell in WebAssembly.
        """
        order = topological_order(graph)
        results: dict[str, NodeResult] = {}
        fingerprints: dict[str, str] = {}
        fresh = fresh_nodes(graph, self.registry)
        # the nodes that open or make the edited models: their model is reused
        openers = {
            node_id
            for node_id in model_producers(graph, self.registry)
            if not self.registry.get(graph.node(node_id).type).has_side_effects
        }
        recorded: list[Any] = []

        for node_id in order:
            instance = graph.node(node_id)
            node_cls = self.registry.get(instance.type)
            fingerprints[node_id] = self._fingerprint(graph, instance, fingerprints)
            if on_start is not None:
                on_start(node_id)
            result = self._run_node(
                graph,
                instance,
                node_cls,
                results,
                fingerprints,
                use_cache=node_id not in fresh or node_id in openers,
            )
            results[node_id] = result
            if node_id in openers and result.status == "ok":
                for model in models_in(result.outputs):
                    record(model, opened=not result.cached)
                    recorded.append(model)
            for model in recorded:
                limit(model)
            if on_result is not None:
                on_result(node_id, result)

        # Drop cache entries of nodes that were deleted from the graph.
        for node_id in list(self._cache):
            if node_id not in results:
                del self._cache[node_id]
        return results

    # --- Internals ------------------------------------------------------------

    def _run_node(
        self,
        graph: Graph,
        instance: NodeInstance,
        node_cls: type[Node],
        results: dict[str, NodeResult],
        fingerprints: dict[str, str],
        use_cache: bool = True,
    ) -> NodeResult:
        if not instance.enabled:
            return NodeResult(status="disabled")
        if node_cls.runs_code and not self.allow_code:
            return NodeResult(status="error", error=SCRIPTS_OFF)

        # Skip the node if an upstream node did not deliver data.
        for edge in graph.incoming(instance.id):
            upstream = results[edge.source]
            if upstream.status != "ok":
                return NodeResult(
                    status="skipped",
                    error=f"Waits for '{edge.source}', which has no result",
                    hint={"kind": "upstream", "node": edge.source},
                )

        start = time.perf_counter()
        try:
            inputs = self._collect_inputs(graph, instance, node_cls, results)
        except MissingInput as exc:
            source = SUGGESTED_SOURCE.get(exc.port.type)
            return NodeResult(
                status="skipped",
                error=str(exc),
                hint={
                    "kind": "missing_input",
                    "port": exc.port.name,
                    "type": exc.port.type.value,
                    "suggest": source if source and source in self.registry else None,
                    "widget": exc.port.widget,  # "file": the editor offers the file dialog
                },
            )
        except Exception as exc:
            return _error_result(exc, start)

        # Nodes that read files: the file's change time is part of the
        # fingerprint, so re-uploading "model.ifc" recomputes everything after it.
        fingerprint = _add_file_state(fingerprints[instance.id], node_cls, inputs)
        fingerprints[instance.id] = fingerprint
        cached = self._cache.get(instance.id)
        if use_cache and cached and cached[0] == fingerprint and not node_cls.has_side_effects:
            # a model the last run edited: back to how this node made it, or run it again
            if all(restore(m) for m in models_in(cached[1]) if is_edited(m)):
                return NodeResult(status="ok", outputs=cached[1], cached=True)

        try:
            node = node_cls(instance.id)
            item_ports = [p.name for p in node_cls.inputs if p.access == Access.ITEM]
            output_names = [p.name for p in node_cls.outputs]
            passthrough = [p.name for p in node_cls.outputs if p.passthrough]
            raw = call_matched(node.run, inputs, item_ports, output_names, passthrough)
            outputs = {name: raw.get(name) for name in output_names}
        except Exception as exc:  # any node error is shown on the node, not raised
            logger.debug("Node %s (%s) failed", instance.id, instance.type, exc_info=True)
            self._cache.pop(instance.id, None)
            return _error_result(exc, start)

        self._cache[instance.id] = (fingerprint, outputs)
        return NodeResult(status="ok", outputs=outputs, duration_ms=_ms_since(start))

    @staticmethod
    def _collect_inputs(
        graph: Graph,
        instance: NodeInstance,
        node_cls: type[Node],
        results: dict[str, NodeResult],
    ) -> dict[str, Any]:
        """Build the keyword arguments for ``Node.run``."""
        incoming = graph.incoming(instance.id)
        inputs: dict[str, Any] = {}
        for port in node_cls.inputs:
            wires = [e for e in incoming if e.target_port == port.name]
            if len(wires) == 1:
                edge = wires[0]
                value = results[edge.source].outputs.get(edge.source_port)
            elif len(wires) > 1:
                # Several wires into one input are merged into one list
                # (same as holding Shift while connecting in Grasshopper).
                value = []
                for edge in wires:
                    item = results[edge.source].outputs.get(edge.source_port)
                    value.extend(item if isinstance(item, list) else [item])
            else:
                value = instance.values.get(port.name, port.default)

            if value is None and not port.optional:
                raise MissingInput(port)
            inputs[port.name] = value
        return inputs

    @staticmethod
    def _fingerprint(graph: Graph, instance: NodeInstance, fingerprints: dict[str, str]) -> str:
        """A hash that changes whenever this node or anything upstream changes."""
        upstream = sorted(
            (e.target_port, e.source_port, fingerprints[e.source])
            for e in graph.incoming(instance.id)
        )
        payload = json.dumps(
            [instance.type, instance.values, instance.enabled, upstream],
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(payload.encode()).hexdigest()


def fresh_nodes(graph: Graph, registry: NodeRegistry) -> set[str]:
    """Nodes that must run again on every run because the graph edits a model.

    Nodes like "Set Property" change the loaded model in place. If "Load IFC"
    came from the cache as it is, the second run would edit the already edited
    model (e.g. "Create Element" would add the walls a second time). So:

    1. find every node with side effects that gets a model (``ifc_file`` input),
    2. walk up the model wires to the nodes that produce that model
       (Load IFC, New IFC, ...): they deliver the model as it was opened
       (the edits taken back, or opened again; see Engine.run),
    3. everything that depends on them runs again too, because it must see
       the model from the start and not elements of the edited one.
    """
    producers = model_producers(graph, registry)
    edges = _known_edges(graph)
    fresh = set(producers)
    todo = list(producers)
    while todo:  # step 3: everything downstream
        node_id = todo.pop()
        for edge in edges:
            if edge.source == node_id and edge.target not in fresh:
                fresh.add(edge.target)
                todo.append(edge.target)
    return fresh


def _known_edges(graph: Graph) -> list[Edge]:
    known = {n.id for n in graph.nodes}
    return [e for e in graph.edges if e.source in known and e.target in known]


def model_producers(graph: Graph, registry: NodeRegistry) -> set[str]:
    """The nodes a model that the graph edits comes from (steps 1 and 2 of fresh_nodes)."""
    edges = _known_edges(graph)

    def is_model_wire(edge: Edge) -> bool:
        node_cls = registry.get(graph.node(edge.target).type)
        port = next((p for p in node_cls.inputs if p.name == edge.target_port), None)
        return port is not None and port.type == PortType.IFC_FILE

    editors = [
        n.id
        for n in graph.nodes
        if n.enabled
        and registry.get(n.type).has_side_effects
        and any(e.target == n.id and is_model_wire(e) for e in edges)
    ]
    producers: set[str] = set()
    todo = list(editors)
    while todo:  # step 2: up along model wires
        node_id = todo.pop()
        for edge in edges:
            if edge.target == node_id and is_model_wire(edge) and edge.source not in producers:
                producers.add(edge.source)
                todo.append(edge.source)
    return producers


def topological_order(graph: Graph) -> list[str]:
    """Return node ids so that every node comes after its inputs (Kahn's algorithm).

    Raises:
        GraphError: if a wire points to a missing node or the graph has a loop.
    """
    ids = [n.id for n in graph.nodes]
    if len(ids) != len(set(ids)):
        raise GraphError("Two nodes have the same id")
    known = set(ids)
    in_degree = dict.fromkeys(ids, 0)
    children: dict[str, list[str]] = {i: [] for i in ids}
    for edge in graph.edges:
        if edge.source not in known or edge.target not in known:
            raise GraphError(f"Wire {edge.source} -> {edge.target} points to a missing node")
        in_degree[edge.target] += 1
        children[edge.source].append(edge.target)

    queue = deque(i for i in ids if in_degree[i] == 0)
    order: list[str] = []
    while queue:
        node_id = queue.popleft()
        order.append(node_id)
        for child in children[node_id]:
            in_degree[child] -= 1
            if in_degree[child] == 0:
                queue.append(child)

    if len(order) != len(ids):
        raise GraphError("The graph contains a loop (cycle); wires must not go in circles")
    return order


def _error_result(exc: Exception, start: float) -> NodeResult:
    return NodeResult(
        status="error", error=f"{type(exc).__name__}: {exc}", duration_ms=_ms_since(start)
    )


def _add_file_state(fingerprint: str, node_cls: type[Node], inputs: dict[str, Any]) -> str:
    """Extend a fingerprint with size + change time of the files a node reads."""
    if not node_cls.file_inputs:
        return fingerprint
    states = []
    for name in node_cls.file_inputs:
        value = inputs.get(name)
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, str):
                path = resolve(item)
                stat = path.stat() if path.is_file() else None
                states.append(f"{path}:{stat.st_mtime_ns}:{stat.st_size}" if stat else f"{path}:-")
    return hashlib.sha256((fingerprint + "|".join(states)).encode()).hexdigest()


def _ms_since(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)
