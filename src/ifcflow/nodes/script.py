# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Lukas Stoeckli
"""Python Script node for advanced users (like the GhPython component).

SECURITY: the code runs with full Python rights, exactly like a normal Python
script. That is fine on your own computer or in the browser (Pyodide), but
NEVER expose the IfcFlow server to the internet. It listens on 127.0.0.1 only.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell

from ifcflow.core.node import Node, Port
from ifcflow.core.registry import register_node
from ifcflow.core.types import Access, PortType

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
