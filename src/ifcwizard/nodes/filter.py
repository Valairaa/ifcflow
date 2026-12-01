# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Filter elements with a condition written as a sentence (see ifcwizard/condition.py).

    Select "IfcWall" ─> Filter Elements ("IsExternal = wahr und Volumen > 2") ─> Set Property

One node instead of a chain of Get Property, Compare, And, Or and List Filter.
"""

from __future__ import annotations

import re
from typing import Any

from ifcwizard.condition import ElementValues, evaluate, parse
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType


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


@register_node
class ElementsByGlobalId(Node):
    type_id = "ifc.by_global_id"
    label = "Elements by GlobalId"
    category = "IFC / Query"
    description = (
        "Finds elements by their GlobalIds (separated by comma, space or new line). "
        "Created by 'Use as selection' after picking elements in the 3D view."
    )
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port(
            "global_ids", PortType.STRING, "GlobalIds, e.g. 2O2Fr$t4X7Zf8NOew3FLOH, ...", default=""
        ),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT),
        Port("count", PortType.NUMBER),
        Port("missing", PortType.STRING, "GlobalIds that are not in the model"),
    ]

    def run(self, file: Any, global_ids: Any) -> dict[str, Any]:
        texts = global_ids if isinstance(global_ids, list) else [global_ids]
        wanted = [part for text in texts for part in re.split(r"[\s,;]+", str(text or "")) if part]
        found, missing = [], []
        for guid in dict.fromkeys(wanted):  # each once, in the given order
            try:
                found.append(file.by_guid(guid))
            except RuntimeError:
                missing.append(guid)
        return {"elements": found, "count": len(found), "missing": missing}
