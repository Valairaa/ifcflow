# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""Filter elements with a condition written as a sentence (see ifcflow/condition.py).

    Select "IfcWall" ─> Filter Elements ("IsExternal = wahr und Volumen > 2") ─> Set Property

One node instead of a chain of Get Property, Compare, And, Or and List Filter.
"""

from __future__ import annotations

from typing import Any

from ifcflow.condition import ElementValues, evaluate, parse
from ifcflow.core.node import Node, Port
from ifcflow.core.registry import register_node
from ifcflow.core.types import Access, PortType


@register_node
class FilterElements(Node):
    type_id = "ifc.filter"
    label = "Filter Elements"
    category = "IFC / Query"
    description = (
        "Keeps the elements that fulfil a condition written as a sentence, e.g. "
        "'IsExternal = true and Volume > 2 or Name contains \"Outer\"'. Works in "
        "German (und, oder, nicht, enthält), English and French."
    )
    inputs = [
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port(
            "condition",
            PortType.STRING,
            "e.g. IsExternal = wahr und Volumen > 2",
            default="IsExternal = wahr",
        ),
    ]
    outputs = [
        Port("kept", PortType.ELEMENT, "Elements that fulfil the condition"),
        Port("rest", PortType.ELEMENT, "All others"),
        Port("mask", PortType.BOOLEAN, "True / False per element (for List Filter)"),
        Port("count", PortType.NUMBER),
    ]

    def run(self, elements: Any, condition: str) -> dict[str, Any]:
        tree = parse(condition)  # a mistake in the text is reported once, with its position
        items = [e for e in (elements if isinstance(elements, list) else [elements]) if e]
        mask = [evaluate(tree, ElementValues(e).get) for e in items]
        kept = [e for e, ok in zip(items, mask, strict=True) if ok]
        rest = [e for e, ok in zip(items, mask, strict=True) if not ok]
        return {"kept": kept, "rest": rest, "mask": mask, "count": len(kept)}
