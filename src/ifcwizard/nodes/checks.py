# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Model checks: clash detection between two groups of elements.

Typical use (no code)::

    Select "IfcPipeSegment" ─┐
                             ├─> Clash Check ─> Write Table (clashes.xlsx)
    Select "IfcWall"        ─┘

How it works: IfcOpenShell builds the exact solid geometry (BRep) of both
groups and puts it into a spatial search tree. Then, for every element of
group A, the tree is asked which elements it intersects. That runs with one
thread, so it also works in the browser (WebAssembly has no threads). The
faster multi-threaded ``clash_intersection_many`` does not.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.ifcopenshell_wrapper as wrapper

from ifcwizard.colors import Coloring
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType

# Clashes in the 3D view: elements of group A red, of group B orange.
CLASH_A = "#ff3b30"
CLASH_B = "#ff9500"


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _describe(element: ifcopenshell.entity_instance, prefix: str) -> dict[str, Any]:
    return {
        f"{prefix} GlobalId": getattr(element, "GlobalId", None),
        f"{prefix} Class": element.is_a(),
        f"{prefix} Name": getattr(element, "Name", None),
    }


def find_clashes(
    file: ifcopenshell.file,
    group_a: list[ifcopenshell.entity_instance],
    group_b: list[ifcopenshell.entity_instance],
    clearance: float = 0.0,
) -> list[tuple[ifcopenshell.entity_instance, ifcopenshell.entity_instance]]:
    """Return pairs (a, b) whose solids intersect (or come closer than ``clearance`` m)."""
    with_geometry = {e for e in group_a + group_b if getattr(e, "Representation", None)}
    if not with_geometry:
        return []
    settings = ifcopenshell.geom.settings()
    # NATIVE = exact BRep solids (needed for tree.select on shapes)
    settings.set("iterator-output", wrapper.NATIVE)
    tree = ifcopenshell.geom.tree()
    iterator = ifcopenshell.geom.iterator(settings, file, 1, include=list(with_geometry))
    if iterator.initialize():
        while True:
            tree.add_element(iterator.get())
            if not iterator.next():
                break

    b_ids = {e.id() for e in group_b}
    pairs: list[tuple[ifcopenshell.entity_instance, ifcopenshell.entity_instance]] = []
    seen: set[tuple[int, int]] = set()
    for a in sorted(group_a, key=lambda e: e.id()):
        if a not in with_geometry:
            continue
        for b in tree.select(a, extend=float(clearance)):
            if b.id() == a.id() or b.id() not in b_ids:
                continue
            key = (min(a.id(), b.id()), max(a.id(), b.id()))  # A×B and B×A only once
            if key in seen:
                continue
            seen.add(key)
            pairs.append((a, b))
    return pairs


@register_node
class ClashCheck(Node):
    type_id = "check.clash"
    label = "Clash Check"
    category = "IFC / Check"
    description = (
        "Finds elements of group A that intersect elements of group B, e.g. pipes "
        "through walls. Elements that only touch (a column standing on a slab) don't "
        "clash; 'clearance' (m) also reports elements closer than that, touching ones too."
    )
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("group_a", PortType.ELEMENT, access=Access.LIST),
        Port("group_b", PortType.ELEMENT, access=Access.LIST),
        Port("clearance", PortType.NUMBER, default=0.0, optional=True, description="metres"),
    ]
    outputs = [
        Port("clashes", PortType.ANY, description="One row per clash (for Write Table)"),
        Port("count", PortType.NUMBER),
        Port("elements_a", PortType.ELEMENT, description="Elements of A that clash"),
        Port("elements_b", PortType.ELEMENT, description="Elements of B that clash"),
        Port("coloring", PortType.ANY, description="3D view: A red, B orange"),
    ]

    def run(
        self, file: ifcopenshell.file, group_a: Any, group_b: Any, clearance: float
    ) -> dict[str, Any]:
        pairs = find_clashes(file, _as_list(group_a), _as_list(group_b), clearance or 0.0)
        rows = [
            {"Clash": n, **_describe(a, "A"), **_describe(b, "B")}
            for n, (a, b) in enumerate(pairs, start=1)
        ]
        unique_a = list({a.id(): a for a, _ in pairs}.values())
        unique_b = list({b.id(): b for _, b in pairs}.values())
        coloring = Coloring(
            legend=[
                {"label": "A", "color": CLASH_A, "count": len(unique_a)},
                {"label": "B", "color": CLASH_B, "count": len(unique_b)},
            ]
        )
        for element in unique_a:
            coloring.paint(element, CLASH_A)
        for element in unique_b:
            coloring.paint(element, CLASH_B)
        return {
            "clashes": rows,
            "count": len(rows),
            "elements_a": unique_a,
            "elements_b": unique_b,
            "coloring": coloring,
        }
