# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Python Script node for advanced users (like the GhPython component).

SECURITY (see docs/SECURITY.md): the code runs with full rights, like any
Python script. In the browser it can read everything the IFC Wizard page can
(models, files, localStorage) and send requests from it. Therefore:

* graphs from other people load this node DISABLED (``runs_code = True``),
  the user must look at the code and enable it on purpose;
* NEVER expose the optional IFC Wizard server to the internet (127.0.0.1 only):
  there this node means remote code execution on the server.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType

EXAMPLE = """# Inputs: x, y, file  |  Output: assign to `result`
result = x
"""


@register_node
class PythonScript(Node):
    type_id = "script.python"
    label = "Python Script"
    category = "Script"
    description = "Runs your own Python code. Inputs are x, y and file; set `result`."
    has_side_effects = True  # we can't know what the code does, so never cache
    runs_code = True
    inputs = [
        Port("code", PortType.STRING, default=EXAMPLE, widget="code"),
        # LIST access: x and y arrive exactly as connected (whole lists).
        Port("x", PortType.ANY, optional=True, access=Access.LIST),
        Port("y", PortType.ANY, optional=True, access=Access.LIST),
        Port("file", PortType.IFC_FILE, optional=True),
    ]
    outputs = [Port("result", PortType.ANY)]

    def run(self, code: str, x: Any, y: Any, file: Any) -> dict[str, Any]:
        namespace: dict[str, Any] = {
            "x": x,
            "y": y,
            "file": file,
            "ifcopenshell": ifcopenshell,
            "result": None,
        }
        exec(compile(code, f"<script {self.node_id}>", "exec"), namespace)  # noqa: S102
        return {"result": namespace.get("result")}
