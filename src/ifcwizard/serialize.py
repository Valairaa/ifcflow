# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Turn node results into JSON for the editor and the CLI.

IFC objects can't be sent as JSON, so we send a short description instead
(for elements: GlobalId, class and name, which the 3D view uses for highlighting).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import ifcopenshell

from ifcwizard.colors import Coloring
from ifcwizard.core.engine import Engine, NodeResult
from ifcwizard.core.graph import Graph
from ifcwizard.mesh import Mesh
from ifcwizard.scene import model_key
from ifcwizard.vector import Vector

MAX_ITEMS = 200  # long lists are cut so the editor stays fast


def to_json(value: Any, depth: int = 0) -> Any:
    """Convert any node output into JSON-compatible data."""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, ifcopenshell.file):
        return {"kind": "ifc_file", "schema": value.schema, "model": model_key(value)}
    if isinstance(value, ifcopenshell.entity_instance):
        return {
            "kind": "element",
            "model": model_key(value.file),  # to highlight it in the 3D view
            "id": value.id(),
            "ifc_class": value.is_a(),
            "global_id": getattr(value, "GlobalId", None),
            "name": getattr(value, "Name", None),
        }
    if isinstance(value, Mesh):
        return value.summary()
    if isinstance(value, Vector):
        return value.to_json()
    if isinstance(value, Coloring):
        return value.to_json()
    if depth > 10:
        return "…"
    if isinstance(value, dict):
        return {str(k): to_json(v, depth + 1) for k, v in value.items()}
    if isinstance(value, list | tuple | set):
        items = list(value)
        data = [to_json(v, depth + 1) for v in items[:MAX_ITEMS]]
        if len(items) > MAX_ITEMS:
            data.append(f"… {len(items) - MAX_ITEMS} more")
        return data
    return repr(value)


def run_to_json(
    engine: Engine,
    graph: Graph,
    on_result: Callable[[str, NodeResult], None] | None = None,
    on_start: Callable[[str], None] | None = None,
) -> dict[str, dict[str, Any]]:
    """Run ``graph`` and return every node result as JSON data.

    Each result is converted right after its node ran, before a later node
    can delete elements from the model (see ``Engine.run``). ``on_result``
    is called at the same moment (e.g. to collect things for the 3D view),
    ``on_start(node_id)`` before each node.
    """
    report: dict[str, dict[str, Any]] = {}

    def convert(node_id: str, result: NodeResult) -> None:
        report[node_id] = result_to_json(result)
        if on_result is not None:
            on_result(node_id, result)

    engine.run(graph, on_result=convert, on_start=on_start)
    return report


def result_to_json(result: NodeResult) -> dict[str, Any]:
    """JSON form of one node result."""
    return {
        "status": result.status,
        "error": result.error,
        "duration_ms": result.duration_ms,
        "cached": result.cached,
        "hint": result.hint,
        "outputs": {name: to_json(value) for name, value in result.outputs.items()},
    }
