# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""ifcwizard/related.py: which nodes fit before and after a node."""

from __future__ import annotations

from typing import Any

import pytest

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import registry
from ifcwizard.core.types import PortType
from ifcwizard.introspect import param_docs
from ifcwizard.nodes import load_builtin_nodes
from ifcwizard.nodes.generated import ifc_classes_in
from ifcwizard.related import related, score

E, F, S = PortType.ELEMENT, PortType.IFC_FILE, PortType.STRING


def node(type_id: str, ins: list[Port], outs: list[Port], category: str = "Test") -> type[Node]:
    def run(self: Node, **_: Any) -> dict[str, Any]:
        return {}

    attrs = {"type_id": type_id, "label": type_id, "category": category, "run": run}
    return type(type_id.replace(".", "_"), (Node,), {**attrs, "inputs": ins, "outputs": outs})


ADD_CONTEXT = node("api.context.add_context", [Port("file", F)], [Port("result", E)])
ASSIGN_CONTAINER = node(
    "api.spatial.assign_container",
    [Port("products", E), Port("relating_structure", E)],
    [Port("result", E, ifc_classes=("IfcRelContainedInSpatialStructure",))],
)
ADD_WALL = node(
    "api.geometry.add_wall_representation",
    [Port("context", E), Port("thickness", PortType.NUMBER)],
    [Port("result", E, ifc_classes=("IfcShapeRepresentation",))],
)
SELECT = node("ifc.select", [Port("file", F), Port("query", S)], [Port("elements", E)])
SET_PROPERTY = node("ifc.set_property", [Port("elements", E)], [Port("elements", E)])
STOREYS = node("ifc.storeys", [Port("file", F)], [Port("storeys", E)])
FLAG = node("api.x.flagged", [Port("should_map_representations", PortType.ANY)], [])


def test_a_result_is_what_the_function_name_says():
    assert score(ADD_CONTEXT, ADD_CONTEXT.outputs[0], ADD_WALL, ADD_WALL.inputs[0]) > 0
    # assign_container returns a relationship, not a container
    out = ASSIGN_CONTAINER.outputs[0]
    assert score(ASSIGN_CONTAINER, out, ASSIGN_CONTAINER, ASSIGN_CONTAINER.inputs[1]) == 0


def test_typed_in_values_and_loose_any_ports_get_no_suggestion():
    assert score(ADD_WALL, ADD_WALL.outputs[0], ADD_WALL, ADD_WALL.inputs[1]) == 0
    assert score(ADD_WALL, ADD_WALL.outputs[0], FLAG, FLAG.inputs[0]) == 0


def test_before_and_next_from_the_same_thing():
    found = related([ADD_CONTEXT, ADD_WALL, ASSIGN_CONTAINER, SELECT, STOREYS], core=set())
    assert found["api.geometry.add_wall_representation"]["before"]["context"] == [
        ["api.context.add_context", "result"]
    ]
    assert ["api.geometry.add_wall_representation", "result", "context"] in found[
        "api.context.add_context"
    ]["next"]
    # a storey is a container; any element fits "products"
    before = found["api.spatial.assign_container"]["before"]
    assert before["relating_structure"] == [["ifc.storeys", "storeys"]]
    assert ["ifc.select", "elements"] in before["products"]


def test_a_node_that_passes_its_input_on_is_no_source():
    found = related([SELECT, SET_PROPERTY, ASSIGN_CONTAINER], core=set())
    sources = found["api.spatial.assign_container"]["before"]["products"]
    assert ["ifc.set_property", "elements"] not in sources
    assert ["api.spatial.assign_container", "elements", "products"] in found["ifc.set_property"][
        "next"
    ]


def test_docstrings_name_the_ifc_classes():
    doc = (
        "Add a wall.\n\n:param context: The IfcGeometricRepresentationContext for the\n"
        "    representation.\n:param length: The length.\n:return: IfcShapeRepresentation."
    )
    docs = param_docs(doc)
    assert ifc_classes_in(docs["context"]) == ("IfcGeometricRepresentationContext",)
    assert docs["length"] == "The length."
    assert ifc_classes_in(docs["return"]) == ("IfcShapeRepresentation",)


@pytest.fixture(scope="module")
def all_nodes():
    load_builtin_nodes()
    return related(registry.all(), core={"ifc.select", "ifc.storeys"})


def test_modelling_with_ifcopenshell_shows_what_comes_before(all_nodes):
    """The case from practice: a shape needs a context, and the shape goes onto a product."""
    wall = all_nodes["api.geometry.add_wall_representation"]
    assert ["api.context.add_context", "result"] in wall["before"]["context"]
    assert ["api.geometry.assign_representation", "result", "representation"] in wall["next"]
    assign = all_nodes["api.geometry.assign_representation"]["before"]
    assert ["api.geometry.add_wall_representation", "result"] in assign["representation"]
    assert ["ifc.select", "elements"] in assign["product"]
