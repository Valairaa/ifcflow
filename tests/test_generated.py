# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Tests for nodes generated from IfcOpenShell functions."""

from __future__ import annotations

from ifcwizard.core import Edge, Engine, Graph, NodeInstance, NodeRegistry, PortType
from ifcwizard.core.types import Access, port_type_from_hint
from ifcwizard.nodes.generated import register_generated_nodes


def test_type_hint_mapping():
    assert port_type_from_hint("file") == (PortType.IFC_FILE, Access.ITEM)
    assert port_type_from_hint("list[entity_instance]") == (PortType.ELEMENT, Access.LIST)
    assert port_type_from_hint("Optional[str]") == (PortType.STRING, Access.ITEM)
    assert port_type_from_hint("bool") == (PortType.BOOLEAN, Access.ITEM)
    assert port_type_from_hint("Optional[dict[str, Any]]") == (PortType.DICT, Access.ITEM)


def test_every_function_becomes_a_node():
    registry = NodeRegistry()
    added = register_generated_nodes(registry)
    assert added > 500  # IfcOpenShell 0.8/0.9 has ~670 functions
    spec = registry.get("api.root.create_entity").spec()
    assert spec["inputs"][0]["type"] == "ifc_file"
    assert {o["name"] for o in spec["outputs"]} == {"result", "file"}


def test_generated_nodes_run_in_a_graph(small_model):
    from ifcwizard.core.registry import registry
    from ifcwizard.nodes import load_builtin_nodes

    load_builtin_nodes(include_plugins=False)  # adds generated nodes to the global registry
    graph = Graph(
        nodes=[
            NodeInstance("load", "ifc.load", values={"path": str(small_model)}),
            NodeInstance("new", "api.root.create_entity", values={"ifc_class": "IfcColumn"}),
            NodeInstance("sel", "ifc.select", values={"query": "IfcColumn"}),
        ],
        edges=[
            Edge("load", "file", "new", "file"),
            # use the "file" pass-through output to continue the chain
            Edge("new", "file", "sel", "file"),
        ],
    )
    results = Engine(registry).run(graph)
    assert results["new"].status == "ok", results["new"].error
    assert results["sel"].outputs["count"] == 1
