# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""The engine executes a graph.

Steps for every run:

1. Sort the nodes so that each node runs after the nodes it depends on
   (topological sort). Loops (cycles) are not allowed.
2. For each node, collect its input values from the wires or from ``values``.
3. If nothing changed since the last run, reuse the cached outputs
   (important for large IFC models). Otherwise call the node.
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
from dataclasses import dataclass, field
from typing import Any, Literal

from ifcflow.core.graph import Graph, NodeInstance
from ifcflow.core.matching import call_matched
from ifcflow.core.node import Node
from ifcflow.core.registry import NodeRegistry
from ifcflow.core.registry import registry as default_registry
from ifcflow.core.types import Access
from ifcflow.workspace import resolve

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


class GraphError(ValueError):
    """The graph itself is invalid (unknown node, loop, bad wire, ...)."""


class Engine:
    """Runs graphs and remembers results between runs (incremental updates)."""

    def __init__(self, registry: NodeRegistry | None = None) -> None:
        self.registry = registry or default_registry
        # node id -> (fingerprint, outputs) of the last successful run
        self._cache: dict[str, tuple[str, dict[str, Any]]] = {}

    def clear_cache(self) -> None:
        """Forget all cached results (forces a full recompute next time)."""
        self._cache.clear()

    # --- Public API -----------------------------------------------------------

    def run(self, graph: Graph) -> dict[str, NodeResult]:
        """Execute ``graph`` and return a result for every node id."""
        order = topological_order(graph)
        results: dict[str, NodeResult] = {}
        fingerprints: dict[str, str] = {}

        for node_id in order:
            instance = graph.node(node_id)
            node_cls = self.registry.get(instance.type)
            fingerprints[node_id] = self._fingerprint(graph, instance, fingerprints)
            results[node_id] = self._run_node(graph, instance, node_cls, results, fingerprints)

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
    ) -> NodeResult:
        if not instance.enabled:
            return NodeResult(status="disabled")

        # Skip the node if an upstream node did not deliver data.
        for edge in graph.incoming(instance.id):
            upstream = results[edge.source]
            if upstream.status != "ok":
                return NodeResult(status="skipped", error=f"Input from '{edge.source}' is missing")

        start = time.perf_counter()
        try:
            inputs = self._collect_inputs(graph, instance, node_cls, results)
        except Exception as exc:
            return _error_result(exc, start)

        # Nodes that read files: the file's change time is part of the
        # fingerprint, so re-uploading "model.ifc" recomputes everything after it.
        fingerprint = _add_file_state(fingerprints[instance.id], node_cls, inputs)
        fingerprints[instance.id] = fingerprint
        cached = self._cache.get(instance.id)
        if cached and cached[0] == fingerprint and not node_cls.has_side_effects:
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
                raise ValueError(f"Input '{port.name}' needs a value")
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
