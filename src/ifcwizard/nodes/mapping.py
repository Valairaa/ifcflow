# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Map values with a small "if -> then" table (like IFS / WENNS in Excel).

    Get Property (FireRating) ─> Map Values ─> Color Elements

    if        then
    EI30      orange
    EI60      green
    > 90      blue        (comparison with a number)
    EI*       grey        (pattern, * = anything)
    *         red         (everything else)

The first row that fits wins. Instead of nested If / Else nodes.
"""

from __future__ import annotations

import fnmatch
import re
from typing import Any

from ifcwizard.condition import compare, literal
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType

DEFAULT_TABLE = [
    {"if": "EI30", "then": "orange"},
    {"if": "EI60", "then": "green"},
    {"if": "*", "then": "grey"},
]
_COMPARISON = re.compile(r"^\s*(>=|<=|!=|<>|≠|≥|≤|>|<|=)\s*(.+)$")
_OPERATORS = {"<>": "!=", "≠": "!=", "≥": ">=", "≤": "<="}
ELSE_WORDS = {"*", "sonst", "else", "sinon", ""}


def rule_pairs(table: Any) -> list[tuple[Any, Any]]:
    """(if, then) per row; a row is a dict (first two columns) or a [if, then] pair."""
    pairs = []
    for row in table if isinstance(table, list) else [table]:
        if isinstance(row, dict) and row:
            values = list(row.values())
            pairs.append((values[0], values[1] if len(values) > 1 else None))
        elif isinstance(row, list | tuple) and row:
            pairs.append((row[0], row[1] if len(row) > 1 else None))
    return pairs


def fits(value: Any, rule: Any) -> bool:
    """Does a value fit the "if" cell of a row?"""
    if rule is None or (isinstance(rule, str) and rule.strip().lower() in ELSE_WORDS):
        return True
    if isinstance(rule, str):
        match = _COMPARISON.match(rule)
        if match:
            operator = _OPERATORS.get(match.group(1), match.group(1))
            return compare(value, operator, literal(match.group(2)))
        if "*" in rule or "?" in rule:
            return value is not None and fnmatch.fnmatch(str(value).lower(), rule.lower())
    try:
        rule = literal(rule)
    except ValueError:  # odd characters: compare as plain text
        pass
    return compare(value, "=", rule)


@register_node
class MapValues(Node):
    type_id = "data.map_values"
    label = "Map Values"
    category = "Logic"
    description = (
        "Looks a value up in an 'if -> then' table, like IFS in Excel: e.g. EI30 -> "
        "orange, EI60 -> green. 'If' can be a value, a comparison ('> 100'), a "
        "pattern ('EI*') or '*' for everything else. The first fitting row wins."
    )
    inputs = [
        Port("value", PortType.ANY),
        Port("table", PortType.ANY, access=Access.LIST, default=DEFAULT_TABLE, widget="mapping"),
        Port("otherwise", PortType.ANY, "Result when no row fits", optional=True),
    ]
    outputs = [Port("result", PortType.ANY), Port("matched", PortType.BOOLEAN)]

    def run(self, value: Any, table: Any, otherwise: Any = None) -> dict[str, Any]:
        for rule, result in rule_pairs(table):
            if fits(value, rule):
                return {"result": result, "matched": True}
        return {"result": otherwise, "matched": False}
