# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Colours for the 3D view: names people type, palettes and colourings.

A :class:`Coloring` is what the colour nodes output: which element gets which
colour (by model and element id), the legend, and coloured shapes. The 3D
view applies all colourings of a run; elements without a colour turn light
grey, so the legend can be read at a glance.

Colour names (German / English / French) are the same as in
frontend/src/colors.ts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

NAMED_COLORS: dict[str, str] = {
    "red": "#ff3b30", "rot": "#ff3b30", "rouge": "#ff3b30",
    "orange": "#ff9500",
    "yellow": "#ffcc00", "gelb": "#ffcc00", "jaune": "#ffcc00",
    "green": "#34c759", "grün": "#34c759", "gruen": "#34c759", "vert": "#34c759",
    "mint": "#00c7be", "teal": "#30b0c7", "cyan": "#32ade6",
    "blue": "#007aff", "blau": "#007aff", "bleu": "#007aff",
    "indigo": "#5856d6",
    "purple": "#af52de", "violett": "#af52de", "violet": "#af52de", "lila": "#af52de",
    "pink": "#ff2d55", "rosa": "#ff2d55", "rose": "#ff2d55",
    "brown": "#a2845e", "braun": "#a2845e", "brun": "#a2845e",
    "grey": "#8e8e93", "gray": "#8e8e93", "grau": "#8e8e93", "gris": "#8e8e93",
    "black": "#1d1d1f", "schwarz": "#1d1d1f", "noir": "#1d1d1f",
    "white": "#f5f5f7", "weiss": "#f5f5f7", "weiß": "#f5f5f7", "blanc": "#f5f5f7",
}  # fmt: skip
# For text / yes-no values: clearly different colours, in this order.
CATEGORY_PALETTE = [
    "#007aff", "#ff9500", "#34c759", "#ff2d55", "#af52de",
    "#00c7be", "#ffcc00", "#5856d6", "#a2845e", "#32ade6",
]  # fmt: skip
# For numbers: low -> high (blue, teal, green, yellow, red).
GRADIENT = ["#007aff", "#30b0c7", "#34c759", "#ffcc00", "#ff3b30"]
_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}){1,2}$")


def to_hex(value: Any) -> str | None:
    """A colour from a name ("rot", "green") or hex code ("#ff9500"), else None."""
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    if _HEX.match(text):
        if len(text) == 4:
            text = "#" + "".join(c * 2 for c in text[1:])
        return text
    return NAMED_COLORS.get(text)


@dataclass(eq=False)
class Coloring:
    """Colours for the 3D view, the output of the colour nodes."""

    elements: dict[str, dict[int, str]] = field(default_factory=dict)  # model -> id -> hex
    legend: list[dict[str, Any]] = field(default_factory=list)  # label, color, count
    title: str = ""

    def paint(self, element: Any, color: str) -> None:
        from ifcwizard.scene import model_key

        self.elements.setdefault(model_key(element.file), {})[element.id()] = color

    def to_json(self) -> dict[str, Any]:
        return {
            "kind": "coloring",
            "title": self.title,
            "elements": {k: {str(i): c for i, c in v.items()} for k, v in self.elements.items()},
            "legend": self.legend,
        }


__all__ = ["CATEGORY_PALETTE", "GRADIENT", "Coloring", "NAMED_COLORS", "to_hex"]
