# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The graph data model and its JSON file format.

A graph is a list of node instances plus the wires (edges) between them.
It is saved as plain, pretty-printed JSON so it can be versioned with Git::

    {
      "format_version": 1,
      "nodes": [
        {"id": "n1", "type": "ifc.load", "values": {"path": "model.ifc"},
         "position": {"x": 0, "y": 0}, "enabled": true}
      ],
      "edges": [
        {"source": "n1", "source_port": "file", "target": "n2", "target_port": "file"}
      ]
    }

``values`` holds what the user typed into an input that has no wire.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

# Increase this when the file format changes, and add a migration in from_dict().
FORMAT_VERSION = 1


@dataclass
class NodeInstance:
    """One node placed on the canvas."""

    id: str
    type: str  # the node's type_id, e.g. "ifc.load"
    values: dict[str, Any] = field(default_factory=dict)
    position: dict[str, float] = field(default_factory=lambda: {"x": 0.0, "y": 0.0})
    enabled: bool = True  # disabled nodes are skipped (like "Disable" in Grasshopper)


@dataclass
class Edge:
    """A wire from an output port to an input port."""

    source: str  # node id
    source_port: str
    target: str  # node id
    target_port: str


@dataclass
class Graph:
    """A complete node graph."""

    nodes: list[NodeInstance] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    format_version: int = FORMAT_VERSION
    # Frames drawn around groups of nodes in the editor (title, colour, box).
    # Only for people reading the graph: the engine ignores them.
    frames: list[dict[str, Any]] = field(default_factory=list)

    # --- Helpers --------------------------------------------------------------

    def node(self, node_id: str) -> NodeInstance:
        """Return the node with ``node_id`` or raise ``KeyError``."""
        for node in self.nodes:
            if node.id == node_id:
                return node
        raise KeyError(f"No node with id '{node_id}'")

    def incoming(self, node_id: str) -> list[Edge]:
        """All wires that end at ``node_id``."""
        return [e for e in self.edges if e.target == node_id]

    # --- JSON -----------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Convert to plain Python data (ready for ``json.dumps``)."""
        data: dict[str, Any] = {
            "format_version": self.format_version,
            "nodes": [asdict(n) for n in self.nodes],
            "edges": [asdict(e) for e in self.edges],
        }
        if self.frames:
            data["frames"] = self.frames
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Graph:
        """Create a graph from parsed JSON. Raises ``ValueError`` on bad input."""
        version = data.get("format_version", FORMAT_VERSION)
        if version > FORMAT_VERSION:
            raise ValueError(
                f"Graph format {version} is newer than supported ({FORMAT_VERSION}). "
                "Please update IFC Wizard."
            )
        try:
            nodes = [NodeInstance(**n) for n in data.get("nodes", [])]
            edges = [Edge(**e) for e in data.get("edges", [])]
        except TypeError as exc:
            raise ValueError(f"Invalid graph file: {exc}") from exc
        frames = [f for f in data.get("frames", []) if isinstance(f, dict)]
        return cls(nodes=nodes, edges=edges, format_version=FORMAT_VERSION, frames=frames)

    def save(self, path: str | Path) -> None:
        """Write the graph to a JSON file (sorted keys -> clean Git diffs)."""
        text = json.dumps(self.to_dict(), indent=2, sort_keys=True, ensure_ascii=False)
        Path(path).write_text(text + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> Graph:
        """Read a graph from a JSON file."""
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
