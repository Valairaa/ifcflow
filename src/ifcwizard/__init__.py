# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""IFC Wizard: visual node-based programming for IFC, powered by IfcOpenShell.

Quick start in Python (without the editor)::

    from ifcwizard.core import Engine, Graph
    from ifcwizard.nodes import load_builtin_nodes

    load_builtin_nodes()
    results = Engine().run(Graph.load("examples/count_walls.json"))
"""

__version__ = "0.1.0"
