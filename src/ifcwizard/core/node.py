# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The base class for every node.

How to write a new node (that's all you need)::

    from ifcwizard.core.node import Node, Port
    from ifcwizard.core.registry import register_node
    from ifcwizard.core.types import PortType

    @register_node
    class AddNumbers(Node):
        type_id = "math.add"            # unique, never change it later!
        label = "Add"
        category = "Math"
        description = "Adds two numbers."
        inputs = [Port("a", PortType.NUMBER, default=0), Port("b", PortType.NUMBER, default=0)]
        outputs = [Port("result", PortType.NUMBER)]

        def run(self, a, b):
            return {"result": a + b}

``run`` receives one keyword argument per input and returns a dict with one
entry per output. Lists, caching and errors are handled by the engine.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

from ifcwizard.core.types import PORT_COLORS, Access, PortType


@dataclass(frozen=True)
class Port:
    """An input or output of a node.

    Attributes:
        name: Identifier used in code and in the saved JSON (snake_case).
        type: Data type, decides colour and allowed connections.
        description: Tooltip text in the editor.
        default: Value used when nothing is connected (inputs only).
        optional: If True, the node also runs when the input is empty.
        access: ITEM (one value per run) or LIST (whole list), see types.Access.
        options: Allowed values -> the editor shows a dropdown.
        widget: Optional editor hint: "slider", "toggle", "code",
            "file" (pick a file to read, shows a 📂 button) or
            "output_file" (name of a file the node writes).
        accept: For widget "file": allowed file types, e.g. ".ifc" or ".csv,.xlsx".
        passthrough: Outputs only: hands on an input unchanged (e.g. the IFC
            file after an edit). See core/matching.py.
        ifc_classes: IFC classes the port takes or gives, e.g.
            ("IfcShapeRepresentation",): which nodes fit before and after it
            (see ifcwizard/related.py). Not sent to the editor.
    """

    name: str
    type: PortType = PortType.ANY
    description: str = ""
    default: Any = None
    optional: bool = False
    access: Access = Access.ITEM
    options: tuple[str, ...] | None = None
    widget: str | None = None
    passthrough: bool = False
    accept: str | None = None
    ifc_classes: tuple[str, ...] = ()

    def spec(self) -> dict[str, Any]:
        """JSON description of this port for the editor."""
        return {
            "name": self.name,
            "type": self.type.value,
            "color": PORT_COLORS[self.type],
            "description": self.description,
            "default": _json_safe(self.default),
            "optional": self.optional,
            "access": self.access.value,
            "options": list(self.options) if self.options else None,
            "widget": self.widget,
            "accept": self.accept,
        }


class Node(ABC):
    """Base class for all nodes. Subclass it and implement :meth:`run`."""

    # --- Metadata, set these in your subclass ---------------------------------
    type_id: ClassVar[str]  # unique id, e.g. "ifc.select"
    label: ClassVar[str]  # short name shown on the node
    category: ClassVar[str] = "Misc"  # groups nodes in the search / palette
    description: ClassVar[str] = ""  # tooltip and docs
    docs_url: ClassVar[str | None] = None  # opened by "Help" (F1) in the editor
    inputs: ClassVar[list[Port]] = []
    outputs: ClassVar[list[Port]] = []
    # Nodes with side effects (writing files, editing the model) set this to
    # True so the engine never skips them because of caching.
    has_side_effects: ClassVar[bool] = False
    # Names of inputs that hold a file path this node READS. The engine then
    # notices when the file changes (e.g. uploaded again) and recomputes.
    file_inputs: ClassVar[tuple[str, ...]] = ()
    # True for nodes that execute code written by a user (Python Script).
    # The editor loads such nodes DISABLED when a graph comes from someone
    # else (link, file, clipboard) and asks before running them.
    runs_code: ClassVar[bool] = False

    def __init__(self, node_id: str) -> None:
        self.node_id = node_id

    @abstractmethod
    def run(self, **inputs: Any) -> dict[str, Any]:
        """Compute the outputs from the inputs. Raise an exception on errors."""

    @classmethod
    def spec(cls) -> dict[str, Any]:
        """JSON description of this node type (used by the editor and the docs)."""
        return {
            "type_id": cls.type_id,
            "label": cls.label,
            "category": cls.category,
            "description": cls.description,
            "docs_url": cls.docs_url,
            "runs_code": cls.runs_code,
            "inputs": [p.spec() for p in cls.inputs],
            "outputs": [p.spec() for p in cls.outputs],
        }


def _json_safe(value: Any) -> Any:
    """Return ``value`` if it can be written as JSON, otherwise its text form."""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, list | tuple):
        return [_json_safe(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    return str(value)
