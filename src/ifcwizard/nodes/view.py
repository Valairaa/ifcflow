# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Colours in the 3D view: colour elements or shapes, or colour by a property.

    Select "IfcWall" ─> Color by Property ("FireRating") -> walls coloured, with legend
    Boolean ─ geometry ─> Color ("red")                  -> a red shape

Nothing is written into the model: colours only change what the 3D view
shows (see ifcwizard/colors.py).
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import ifcopenshell

from ifcwizard.colors import CATEGORY_PALETTE, GRADIENT, Coloring, to_hex
from ifcwizard.condition import ElementValues
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.mesh import Mesh
from ifcwizard.nodes.mapping import fits, rule_pairs

CATEGORY = "View"


def _flat(value: Any) -> list[Any]:
    if isinstance(value, list):
        return [x for item in value for x in _flat(item)]
    return [] if value is None else [value]


def _number(value: float) -> str:
    """Readable numbers for the legend: 1020, 3.75, 0.125 (no 1.02e+03)."""
    if abs(value) >= 100:
        return f"{value:.0f}"
    if abs(value) >= 1:
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{value:.3g}"


def _label(value: Any) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return _number(value)
    return str(value)


@register_node
class ColorElements(Node):
    type_id = "view.color"
    label = "Color"
    category = CATEGORY
    description = (
        "Shows elements or shapes in one colour in the 3D view, e.g. 'red', 'grün' "
        "or '#ff9500'. Only the view changes, not the model."
    )
    inputs = [
        Port("items", PortType.ANY, "Elements and / or shapes", access=Access.LIST),
        Port("color", PortType.STRING, default="red"),
        Port("label", PortType.STRING, "Text in the legend", optional=True),
    ]
    outputs = [
        Port("coloring", PortType.ANY, "For the 3D view"),
        Port("geometry", PortType.GEOMETRY, "The shapes, coloured"),
    ]

    def run(self, items: Any, color: str, label: str | None = None) -> dict[str, Any]:
        hex_color = to_hex(color)
        if hex_color is None:
            raise ValueError(f"Unknown colour '{color}'. Use a name like red / rot or #ff9500")
        coloring = Coloring(title=label or "")
        shapes = []
        count = 0
        for item in _flat(items):
            if isinstance(item, ifcopenshell.entity_instance):
                coloring.paint(item, hex_color)
                count += 1
            elif isinstance(item, Mesh):
                shapes.append(Mesh(item.vertices, item.faces, color=hex_color))
                count += 1
        coloring.legend = [{"label": label or color, "color": hex_color, "count": count}]
        return {"coloring": coloring, "geometry": shapes}


@register_node
class ColorByProperty(Node):
    type_id = "view.color_by"
    label = "Color by Property"
    category = CATEGORY
    description = (
        "Colours elements by a property in the 3D view, with a legend: e.g. "
        "'FireRating', 'Klasse', 'Geschoss', 'Volumen' or 'Pset_WallCommon.IsExternal'. "
        "Text and yes/no values get one colour each, numbers a scale from blue to red. "
        "Optional: your own 'if -> then' colour table (EI30 -> orange)."
    )
    inputs = [
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("property", PortType.STRING, "Same names as in Filter Elements", default="Klasse"),
        Port(
            "colors",
            PortType.ANY,
            "Own colours: if -> then (value -> colour)",
            access=Access.LIST,
            optional=True,
            widget="mapping",
        ),
    ]
    outputs = [
        Port("coloring", PortType.ANY, "For the 3D view"),
        Port("legend", PortType.ANY, "One row per colour (for a table)"),
        Port("values", PortType.ANY, "The property value of each element"),
    ]

    def run(self, elements: Any, property: str, colors: Any = None) -> dict[str, Any]:
        items = [e for e in _flat(elements) if isinstance(e, ifcopenshell.entity_instance)]
        values = [ElementValues(e).get(property) for e in items]
        rules = [(rule, to_hex(color)) for rule, color in rule_pairs(colors or [])]
        if rules:
            chosen, legend = self._by_table(values, rules)
        elif (
            values
            and all(
                isinstance(v, int | float) and not isinstance(v, bool)
                for v in values
                if v is not None
            )
            and any(v is not None for v in values)
        ):
            chosen, legend = self._by_scale(values)
        else:
            chosen, legend = self._by_category(values)
        coloring = Coloring(title=property, legend=legend)
        for element, color in zip(items, chosen, strict=True):
            if color:
                coloring.paint(element, color)
        return {"coloring": coloring, "legend": legend, "values": values}

    @staticmethod
    def _by_category(values: list[Any]) -> tuple[list[str], list[dict[str, Any]]]:
        counts = Counter(_label(v) for v in values)
        order = sorted(counts, key=lambda k: (k == "—", k.lower()))
        palette = {k: CATEGORY_PALETTE[i % len(CATEGORY_PALETTE)] for i, k in enumerate(order)}
        if "—" in palette:
            palette["—"] = "#c7c7cc"  # elements without the property: neutral grey
        legend = [{"label": k, "color": palette[k], "count": counts[k]} for k in order]
        return [palette[_label(v)] for v in values], legend

    @staticmethod
    def _by_scale(values: list[Any]) -> tuple[list[str | None], list[dict[str, Any]]]:
        numbers = [float(v) for v in values if v is not None]
        low, high = min(numbers), max(numbers)
        steps = len(GRADIENT)
        width = (high - low) / steps or 1.0

        def step(v: float) -> int:
            return min(steps - 1, int((v - low) / width)) if high > low else 0

        chosen = [GRADIENT[step(float(v))] if v is not None else "#c7c7cc" for v in values]
        legend = []
        for i in range(steps if high > low else 1):
            start, end = low + i * width, low + (i + 1) * width if high > low else high
            count = sum(1 for v in numbers if step(v) == i)
            label = f"{_number(start)} – {_number(end)}" if high > low else _number(low)
            legend.append({"label": label, "color": GRADIENT[i], "count": count})
        missing = sum(1 for v in values if v is None)
        if missing:
            legend.append({"label": "—", "color": "#c7c7cc", "count": missing})
        return chosen, legend

    @staticmethod
    def _by_table(
        values: list[Any], rules: list[tuple[Any, str | None]]
    ) -> tuple[list[str | None], list[dict[str, Any]]]:
        chosen: list[str | None] = []
        counts: Counter[int] = Counter()
        for value in values:
            index = next((i for i, (rule, _) in enumerate(rules) if fits(value, rule)), None)
            chosen.append(rules[index][1] if index is not None else None)
            if index is not None:
                counts[index] += 1
        legend = [
            {"label": str(rule), "color": color or "#c7c7cc", "count": counts[i]}
            for i, (rule, color) in enumerate(rules)
        ]
        return chosen, legend
