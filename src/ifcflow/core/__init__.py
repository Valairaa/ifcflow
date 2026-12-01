# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Core of IfcFlow: data model, node base class, registry and engine.

The core has no dependency on IfcOpenShell, so it stays small and easy to test.
"""

from ifcflow.core.engine import Engine, GraphError, NodeResult
from ifcflow.core.graph import Edge, Graph, NodeInstance
from ifcflow.core.node import Node, Port
from ifcflow.core.registry import NodeRegistry, register_node, registry
from ifcflow.core.types import Access, PortType

__all__ = [
    "Access",
    "Edge",
    "Engine",
    "Graph",
    "GraphError",
    "Node",
    "NodeInstance",
    "NodeRegistry",
    "NodeResult",
    "Port",
    "PortType",
    "register_node",
    "registry",
]
