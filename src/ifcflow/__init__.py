# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""IfcFlow: visual node-based programming for IFC, powered by IfcOpenShell.

Quick start in Python (without the editor)::

    from ifcflow.core import Engine, Graph
    from ifcflow.nodes import load_builtin_nodes

    load_builtin_nodes()
    results = Engine().run(Graph.load("examples/count_walls.json"))
"""

__version__ = "0.1.0"
