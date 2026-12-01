# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Quantities from the geometry: volume, areas, length, width, height.

IfcOpenShell module covered here: ``util.shape``. The values are computed
from the element's shape in its own axes (so "length" runs along a wall).

To store them in the model, wire ``quantities`` into **Set Psets**: it is a
quantity set named like the IFC standard, e.g. ``Qto_WallBaseQuantities``.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.shape

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import PortType


def qto_name(element: ifcopenshell.entity_instance) -> str:
    """Standard quantity set name, e.g. IfcWall -> Qto_WallBaseQuantities."""
    return f"Qto_{element.is_a()[3:]}BaseQuantities"


@register_node
class CalculateQuantities(Node):
    type_id = "ifc.quantities"
    label = "Calculate Quantities"
    category = "IFC / Properties"
    description = (
        "Volume (m³), surface, footprint and side area (m²), length, width and "
        "height (m) from the element's shape. 'quantities' can go into Set Psets."
    )
    docs_url = "https://docs.ifcopenshell.org/autoapi/ifcopenshell/util/shape/index.html"
    inputs = [Port("element", PortType.ELEMENT)]
    outputs = [
        Port("volume", PortType.NUMBER),
        Port("area", PortType.NUMBER, description="whole surface"),
        Port("footprint", PortType.NUMBER, description="seen from above"),
        Port("side_area", PortType.NUMBER, description="one side, e.g. of a wall"),
        Port("length", PortType.NUMBER),
        Port("width", PortType.NUMBER),
        Port("height", PortType.NUMBER),
        Port("quantities", PortType.DICT, description="e.g. Qto_WallBaseQuantities"),
    ]

    def run(self, element: ifcopenshell.entity_instance) -> dict[str, Any]:
        if not getattr(element, "Representation", None):
            raise ValueError(f"{element.is_a()} '{element.Name}' has no shape")
        # Keep "shape" in a variable: if it is freed, "geometry" points to freed memory
        # and every value silently becomes 0.
        shape_element = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), element)
        geometry = shape_element.geometry
        shape = ifcopenshell.util.shape
        values = {
            "volume": shape.get_volume(geometry),
            "area": shape.get_area(geometry),
            "footprint": shape.get_footprint_area(geometry),
            "side_area": shape.get_side_area(geometry),
            "length": shape.get_x(geometry),
            "width": shape.get_y(geometry),
            "height": shape.get_z(geometry),
        }
        values = {k: round(float(v), 6) for k, v in values.items()}
        values["quantities"] = {
            qto_name(element): {
                "Length": values["length"],
                "Width": values["width"],
                "Height": values["height"],
                "GrossVolume": values["volume"],
                "GrossFootprintArea": values["footprint"],
                "GrossSideArea": values["side_area"],
            }
        }
        return values
