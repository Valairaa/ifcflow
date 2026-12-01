# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Parameter nodes: constant values the user types in, and a Panel to look at data.

The ``widget`` hint tells the editor how to draw the input (slider, toggle, ...).
"""

from __future__ import annotations

from typing import Any

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType


@register_node
class NumberSlider(Node):
    """A number chosen with a slider."""

    type_id = "params.number"
    label = "Number Slider"
    category = "Params"
    description = "A number. Drag the slider or type a value."
    inputs = [
        Port("value", PortType.NUMBER, default=1.0, widget="slider"),
        Port("minimum", PortType.NUMBER, default=0.0),
        Port("maximum", PortType.NUMBER, default=10.0),
    ]
    outputs = [Port("value", PortType.NUMBER)]

    def run(self, value: float, minimum: float, maximum: float) -> dict[str, Any]:
        # Clamp to the slider range so the output always matches what is shown.
        return {"value": min(max(value, minimum), maximum)}


@register_node
class Text(Node):
    """A piece of text, e.g. a selector query or a property name."""

    type_id = "params.text"
    label = "Text"
    category = "Params"
    description = "A text value."
    inputs = [Port("text", PortType.STRING, default="")]
    outputs = [Port("text", PortType.STRING)]

    def run(self, text: str) -> dict[str, Any]:
        return {"text": text}


@register_node
class Toggle(Node):
    """True / False switch."""

    type_id = "params.boolean"
    label = "Boolean Toggle"
    category = "Params"
    description = "A True/False switch."
    inputs = [Port("value", PortType.BOOLEAN, default=False, widget="toggle")]
    outputs = [Port("value", PortType.BOOLEAN)]

    def run(self, value: bool) -> dict[str, Any]:
        return {"value": bool(value)}


@register_node
class Panel(Node):
    """Shows whatever is connected. The editor displays the value inside the node."""

    type_id = "params.panel"
    label = "Panel"
    category = "Params"
    description = "Displays incoming data and passes it on unchanged."
    # LIST access: the panel wants to see the whole list, not one item.
    inputs = [Port("data", PortType.ANY, optional=True, access=Access.LIST)]
    outputs = [Port("data", PortType.ANY)]

    def run(self, data: Any) -> dict[str, Any]:
        return {"data": data}
