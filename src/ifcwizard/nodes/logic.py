# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Logic nodes: if / else, and, or, not, all / any.

Like every item node, they work on lists automatically: a list of conditions
gives a list of results ("longest list" matching, see core/matching.py).

Typical use::

    Get Property (IsExternal) ─> If / Else ─ then "EI60", else "EI30" ─> Set Property
"""

from __future__ import annotations

from typing import Any

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType

CATEGORY = "Logic"
_FALSE_TEXT = {"", "false", "0", "no", "nein", "non", "falsch", "off", "none", "null"}


def truthy(value: Any) -> bool:
    """True / False from a value. Text like "false", "0", "no" counts as False."""
    if isinstance(value, str):
        return value.strip().lower() not in _FALSE_TEXT
    if isinstance(value, list | tuple | dict | set):
        return len(value) > 0
    return bool(value)


@register_node
class IfElse(Node):
    type_id = "logic.if"
    label = "If / Else"
    category = CATEGORY
    description = "Gives 'then' when the condition is true, otherwise 'else'."
    inputs = [
        Port("condition", PortType.BOOLEAN, default=True),
        Port("then", PortType.ANY, "Result when true", optional=True),
        Port("else", PortType.ANY, "Result when false", optional=True),
    ]
    outputs = [Port("result", PortType.ANY)]

    def run(self, condition: Any, **values: Any) -> dict[str, Any]:
        return {"result": values.get("then") if truthy(condition) else values.get("else")}


@register_node
class And(Node):
    type_id = "logic.and"
    label = "And"
    category = CATEGORY
    description = "True when a AND b are true."
    inputs = [Port("a", PortType.BOOLEAN, default=True), Port("b", PortType.BOOLEAN, default=True)]
    outputs = [Port("result", PortType.BOOLEAN)]

    def run(self, a: Any, b: Any) -> dict[str, Any]:
        return {"result": truthy(a) and truthy(b)}


@register_node
class Or(Node):
    type_id = "logic.or"
    label = "Or"
    category = CATEGORY
    description = "True when a OR b (or both) are true."
    inputs = [
        Port("a", PortType.BOOLEAN, default=False),
        Port("b", PortType.BOOLEAN, default=False),
    ]
    outputs = [Port("result", PortType.BOOLEAN)]

    def run(self, a: Any, b: Any) -> dict[str, Any]:
        return {"result": truthy(a) or truthy(b)}


@register_node
class Not(Node):
    type_id = "logic.not"
    label = "Not"
    category = CATEGORY
    description = "Turns true into false and false into true."
    inputs = [Port("value", PortType.BOOLEAN, default=True)]
    outputs = [Port("result", PortType.BOOLEAN)]

    def run(self, value: Any) -> dict[str, Any]:
        return {"result": not truthy(value)}


_MODES = ("all", "any", "none", "exactly one")


@register_node
class AllAny(Node):
    type_id = "logic.all_any"
    label = "All / Any"
    category = CATEGORY
    description = (
        "Checks a whole list: are ALL values true, ANY of them, NONE, or exactly one? "
        "E.g. 'are all walls external?'"
    )
    inputs = [
        Port("values", PortType.BOOLEAN, access=Access.LIST),
        Port("mode", PortType.STRING, default="all", options=_MODES),
    ]
    outputs = [Port("result", PortType.BOOLEAN), Port("true_count", PortType.NUMBER)]

    def run(self, values: Any, mode: str) -> dict[str, Any]:
        items = values if isinstance(values, list) else [values]
        count = sum(truthy(v) for v in items)
        results = {
            "all": count == len(items),
            "any": count > 0,
            "none": count == 0,
            "exactly one": count == 1,
        }
        if mode not in results:
            raise ValueError(f"Unknown mode '{mode}'")
        return {"result": results[mode], "true_count": count}
