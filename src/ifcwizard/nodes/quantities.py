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
import ifcopenshell.util.element
import ifcopenshell.util.shape
import ifcopenshell.util.unit

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType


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


def _default_quantity_targets(file: ifcopenshell.file) -> list[ifcopenshell.entity_instance]:
    """Every element and space that has a shape (what a planner wants quantities for)."""
    found = [*file.by_type("IfcElement"), *file.by_type("IfcSpace")]
    return [e for e in found if getattr(e, "Representation", None)]


# Which project unit a quantity is given in (for the column names of the table).
UNIT_OF_QUANTITY = {
    "IfcQuantityLength": "LENGTHUNIT",
    "IfcQuantityArea": "AREAUNIT",
    "IfcQuantityVolume": "VOLUMEUNIT",
    "IfcQuantityWeight": "MASSUNIT",
}


def _unit_suffixes(file: ifcopenshell.file) -> dict[str, str]:
    """Quantity class -> " [mm]", " [m²]", ... (empty when the model has no such unit)."""
    suffixes = {}
    for quantity, unit_type in UNIT_OF_QUANTITY.items():
        unit = ifcopenshell.util.unit.get_project_unit(file, unit_type)
        symbol = ifcopenshell.util.unit.get_unit_symbol(unit) if unit else ""
        suffixes[quantity] = f" [{symbol.replace('2', '²').replace('3', '³')}]" if symbol else ""
    return suffixes


def quantity_table(
    file: ifcopenshell.file,
    elements: list[ifcopenshell.entity_instance],
    results: dict[ifcopenshell.entity_instance, dict[str, dict[str, float]]],
) -> list[dict[str, Any]]:
    """One row per element: GlobalId, class, name and its quantities, e.g. "NetVolume [m³]".

    The unit comes from the quantity written into the model (IfcQuantityLength, ...),
    so a model in millimetres shows "Length [mm]".
    """
    suffixes = _unit_suffixes(file)
    kinds: dict[str, dict[str, str]] = {}  # per quantity set: name -> quantity class

    def kind(element: ifcopenshell.entity_instance, qto: str, name: str) -> str:
        """IfcQuantityLength, ...: read from the model once per set and quantity name."""
        if name not in kinds.setdefault(qto, {}):
            written = ifcopenshell.util.element.get_pset(element, qto) or {}
            quantities = file.by_id(written["id"]).Quantities if "id" in written else []
            kinds[qto].update({q.Name: q.is_a() for q in quantities})
        return kinds[qto].get(name, "")

    rows = []
    for element in elements:
        row: dict[str, Any] = {
            "GlobalId": element.GlobalId,
            "IfcClass": element.is_a(),
            "Name": element.Name,
        }
        for qto, values in results[element].items():
            for name, value in values.items():
                row[name + suffixes.get(kind(element, qto, name), "")] = round(value, 6)
        rows.append(row)
    return rows


def _qto_rules(file: ifcopenshell.file) -> dict[str, Any]:
    """The ifc5d rule set of the IFC standard that fits the model's schema."""
    import ifc5d.qto

    name = "IFC4X3QtoBaseQuantities" if file.schema == "IFC4X3" else "IFC4QtoBaseQuantities"
    return ifc5d.qto.rules[name]


def space_quantities(
    file: ifcopenshell.file, space: ifcopenshell.entity_instance
) -> dict[str, float] | None:
    """Qto_SpaceBaseQuantities from the space's shape, in the model's units.

    Gross and net are the same here (the shape of a space is its net room);
    wall area = perimeter x height, which is exact for straight walls.
    """
    try:
        # Keep the shape in a variable: freeing it invalidates "geometry".
        shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), space)
    except RuntimeError:
        return None
    geometry = shape.geometry
    if not geometry.verts:
        return None
    unit = ifcopenshell.util.unit.calculate_unit_scale
    length = 1 / unit(file)
    area = 1 / unit(file, "AREAUNIT")
    volume = 1 / unit(file, "VOLUMEUNIT")
    shape_util = ifcopenshell.util.shape
    height = float(shape_util.get_z(geometry))
    floor = float(shape_util.get_footprint_area(geometry))
    perimeter = float(shape_util.get_footprint_perimeter(geometry))
    cubic = float(shape_util.get_volume(geometry))
    return {
        "Height": height * length,
        "GrossFloorArea": floor * area,
        "NetFloorArea": floor * area,
        "GrossCeilingArea": floor * area,
        "NetCeilingArea": floor * area,
        "GrossPerimeter": perimeter * length,
        "NetPerimeter": perimeter * length,
        "GrossWallArea": perimeter * height * area,
        "NetWallArea": perimeter * height * area,
        "GrossVolume": cubic * volume,
        "NetVolume": cubic * volume,
    }


@register_node
class GenerateBaseQuantities(Node):
    """Writes the standard Qto_...BaseQuantities sets, computed by IfcOpenShell (ifc5d)."""

    type_id = "ifc.base_quantities"
    label = "Generate Base Quantities"
    category = "IFC / Properties"
    description = (
        "Calculates the standard quantities of the IFC standard (Qto_WallBaseQuantities, "
        "Qto_SlabBaseQuantities, Qto_SpaceBaseQuantities, ...): lengths, areas and "
        "volumes, gross and net (net = without openings), and writes them into the "
        "model. Existing values are updated. Empty 'elements' = all elements and spaces. "
        "'table' lists them with units, e.g. for Write Table (Excel)."
    )
    docs_url = "https://docs.ifcopenshell.org/autoapi/ifc5d/qto/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port(
            "elements",
            PortType.ELEMENT,
            "Empty: all elements and spaces",
            optional=True,
            access=Access.LIST,
        ),
    ]
    outputs = [
        Port("elements", PortType.ELEMENT, "The elements that got quantities"),
        Port("quantities", PortType.DICT, "Per element, in the units of the model"),
        Port("table", PortType.ANY, "One row per element, ready for Write Table (Excel)"),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(self, file: ifcopenshell.file, elements: Any = None) -> dict[str, Any]:
        import ifc5d.qto

        if elements is None or elements == []:
            targets = _default_quantity_targets(file)
        else:
            targets = elements if isinstance(elements, list) else [elements]
            targets = [e for e in targets if getattr(e, "Representation", None)]
        results = ifc5d.qto.quantify(file, set(targets), _qto_rules(file))
        for space in targets:
            if space.is_a("IfcSpace") and not results.get(space):
                values = space_quantities(file, space)  # ifc5d has no rules for spaces
                if values:
                    results[space] = {"Qto_SpaceBaseQuantities": values}
        # a copy: IfcOpenShell's edit_qto removes the values that already exist in the
        # model (e.g. Archicad's Qto sets) from the dict, the outputs would lose them
        ifc5d.qto.edit_qtos(
            file, {e: {q: dict(v) for q, v in s.items()} for e, s in results.items()}
        )
        done = [e for e in targets if results.get(e)]
        return {
            "elements": done,
            "quantities": [
                {
                    qto: {k: round(v, 6) for k, v in values.items()}
                    for qto, values in results[e].items()
                }
                for e in done
            ],
            "table": quantity_table(file, done, results),
            "file": file,
        }
