# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Basic math and comparison nodes."""

from __future__ import annotations

import operator
from typing import Any

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import PortType

_OPERATIONS = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "^": operator.pow,
}

_COMPARISONS = {
    "=": operator.eq,
    "!=": operator.ne,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}


@register_node
class MathOperation(Node):
    """a (+ - * / ^) b. Works on lists automatically (one result per item)."""

    type_id = "math.operation"
    label = "Math"
    category = "Math"
    description = "Calculates a + b, a - b, a * b, a / b or a ^ b."
    inputs = [
        Port("a", PortType.NUMBER, default=0),
        Port("operation", PortType.STRING, default="+", options=tuple(_OPERATIONS)),
        Port("b", PortType.NUMBER, default=0),
    ]
    outputs = [Port("result", PortType.NUMBER)]

    def run(self, a: float, operation: str, b: float) -> dict[str, Any]:
        if operation not in _OPERATIONS:
            raise ValueError(f"Unknown operation '{operation}'")
        return {"result": _OPERATIONS[operation](a, b)}


@register_node
class Compare(Node):
    """Compares two values and returns True/False (useful with List Filter)."""

    type_id = "math.compare"
    label = "Compare"
    category = "Math"
    description = "Compares a and b (=, !=, <, <=, >, >=)."
    inputs = [
        Port("a", PortType.ANY),
        Port("comparison", PortType.STRING, default="=", options=tuple(_COMPARISONS)),
        Port("b", PortType.ANY),
    ]
    outputs = [Port("result", PortType.BOOLEAN)]

    def run(self, a: Any, comparison: str, b: Any) -> dict[str, Any]:
        if comparison not in _COMPARISONS:
            raise ValueError(f"Unknown comparison '{comparison}'")
        return {"result": _COMPARISONS[comparison](a, b)}
