# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""List and data tree nodes (Grasshopper users will know these).

A "data tree" in IFC Wizard is simply a nested list, e.g. ``[[w1, w2], [w3]]``
= two branches. All inputs here use LIST access, so they get the whole list.
"""

from __future__ import annotations

from typing import Any

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType


def _as_list(value: Any) -> list[Any]:
    """Wrap a single value into a list; leave lists unchanged."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def flatten(value: Any) -> list[Any]:
    """Remove all nesting: ``[[1, 2], [3, [4]]] -> [1, 2, 3, 4]``."""
    result: list[Any] = []
    for item in _as_list(value):
        if isinstance(item, list):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result


@register_node
class ListLength(Node):
    type_id = "list.length"
    label = "List Length"
    category = "Lists"
    description = "Number of items in a list."
    inputs = [Port("list", PortType.ANY, access=Access.LIST)]
    outputs = [Port("length", PortType.NUMBER)]

    def run(self, list: Any) -> dict[str, Any]:  # noqa: A002 - port name shown to users
        return {"length": len(_as_list(list))}


@register_node
class ListItem(Node):
    type_id = "list.item"
    label = "List Item"
    category = "Lists"
    description = "Picks the item at an index. Negative indices count from the end."
    inputs = [
        Port("list", PortType.ANY, access=Access.LIST),
        # ITEM access: a list of indices returns several items.
        Port("index", PortType.NUMBER, default=0),
    ]
    outputs = [Port("item", PortType.ANY)]

    def run(self, list: Any, index: float) -> dict[str, Any]:  # noqa: A002
        return {"item": _as_list(list)[int(index)]}


@register_node
class Flatten(Node):
    type_id = "list.flatten"
    label = "Flatten"
    category = "Lists"
    description = "Turns a nested list (data tree) into one flat list."
    inputs = [Port("tree", PortType.ANY, access=Access.LIST)]
    outputs = [Port("list", PortType.ANY)]

    def run(self, tree: Any) -> dict[str, Any]:
        return {"list": flatten(tree)}


@register_node
class Graft(Node):
    type_id = "list.graft"
    label = "Graft"
    category = "Lists"
    description = "Puts every item into its own branch: [a, b] -> [[a], [b]]."
    inputs = [Port("list", PortType.ANY, access=Access.LIST)]
    outputs = [Port("tree", PortType.ANY)]

    def run(self, list: Any) -> dict[str, Any]:  # noqa: A002
        return {"tree": [[item] for item in _as_list(list)]}


@register_node
class FilterByMask(Node):
    """Like Grasshopper's "Cull Pattern": keep items where the mask is True."""

    type_id = "list.filter"
    label = "List Filter"
    category = "Lists"
    description = "Keeps the items whose mask value is True."
    inputs = [
        Port("list", PortType.ANY, access=Access.LIST),
        Port("mask", PortType.BOOLEAN, access=Access.LIST),
    ]
    outputs = [Port("kept", PortType.ANY), Port("removed", PortType.ANY)]

    def run(self, list: Any, mask: Any) -> dict[str, Any]:  # noqa: A002
        items, flags = _as_list(list), _as_list(mask)
        if len(flags) != len(items):
            raise ValueError(f"List has {len(items)} items but mask has {len(flags)}")
        kept = [i for i, keep in zip(items, flags, strict=True) if keep]
        removed = [i for i, keep in zip(items, flags, strict=True) if not keep]
        return {"kept": kept, "removed": removed}
