# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The node registry: a lookup table ``type_id -> Node class``.

The engine uses it to create node objects from a saved graph, and the editor
asks it (via the server) which nodes exist.
"""

from __future__ import annotations

from typing import Any

from ifcwizard.core.node import Node


class NodeRegistry:
    """Holds all known node classes."""

    def __init__(self) -> None:
        self._nodes: dict[str, type[Node]] = {}

    def register(self, node_cls: type[Node], *, replace: bool = False) -> type[Node]:
        """Add a node class. Raises ``ValueError`` if the id is already used."""
        type_id = node_cls.type_id
        if type_id in self._nodes and not replace:
            raise ValueError(f"Node type '{type_id}' is already registered")
        self._nodes[type_id] = node_cls
        return node_cls

    def get(self, type_id: str) -> type[Node]:
        """Return the node class for ``type_id`` or raise ``KeyError`` with a clear message."""
        try:
            return self._nodes[type_id]
        except KeyError:
            raise KeyError(
                f"Unknown node type '{type_id}'. Is the plugin that provides it installed?"
            ) from None

    def __contains__(self, type_id: str) -> bool:
        return type_id in self._nodes

    def __len__(self) -> int:
        return len(self._nodes)

    def all(self) -> list[type[Node]]:
        """All node classes, sorted by category and label."""
        return sorted(self._nodes.values(), key=lambda n: (n.category, n.label))

    def specs(self) -> list[dict[str, Any]]:
        """JSON descriptions of all nodes (sent to the editor)."""
        return [n.spec() for n in self.all()]


# The global registry used by the built-in nodes and plugins.
registry = NodeRegistry()


def register_node(node_cls: type[Node]) -> type[Node]:
    """Class decorator: ``@register_node`` adds the class to the global registry."""
    return registry.register(node_cls)
