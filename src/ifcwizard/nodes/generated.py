# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Generate nodes automatically from IfcOpenShell's own functions.

IfcOpenShell has hundreds of functions with type hints and docstrings
(``ifcopenshell.api.*`` and ``ifcopenshell.util.*``). Instead of writing a
node for each by hand, we read the signature and build a node class:

* each parameter  -> an input port (type guessed from the type hint)
* the return value -> the ``result`` output
* api functions also pass the ``file`` through, so you can chain edits

Generated node ids look like ``api.pset.edit_pset`` or ``util.element.get_type``.
They stay stable as long as IfcOpenShell keeps the function name.

Hand-written nodes in ``ifc.py`` are nicer to use; when a generated node is
used a lot, consider writing a friendly version of it.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterator
from typing import Any

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import NodeRegistry
from ifcwizard.core.types import PortType, literal_options, port_type_from_hint
from ifcwizard.introspect import FunctionInfo, iter_all_functions

logger = logging.getLogger(__name__)

DOCS_BASE = "https://docs.ifcopenshell.org/autoapi/ifcopenshell"


def ifc_classes_in(text: str) -> tuple[str, ...]:
    """IFC class names a docstring mentions, e.g. "The IfcShapeRepresentation" -> its name."""
    return tuple(dict.fromkeys(re.findall(r"\bIfc[A-Z]\w+", text)))


def node_class_from_function(info: FunctionInfo) -> type[Node]:
    """Create a Node subclass that calls ``info.func``."""
    inputs = []
    for param in info.params:
        port_type, access = port_type_from_hint(param.annotation)
        options = literal_options(param.annotation)
        inputs.append(
            Port(
                name=param.name,
                type=port_type,
                description=param.annotation,
                default=param.default,
                # A parameter with a default may be left empty.
                optional=param.has_default,
                access=access,
                options=tuple(options) if options else None,
                ifc_classes=ifc_classes_in(param.doc),
            )
        )

    outputs = []
    if info.return_annotation not in ("None", ""):
        result_type, _ = port_type_from_hint(info.return_annotation)
        outputs.append(
            Port(
                "result",
                result_type,
                description=info.return_annotation,
                ifc_classes=ifc_classes_in(info.return_doc),
            )
        )
    elif info.return_annotation == "":
        outputs.append(Port("result", PortType.ANY))
    passes_file = info.package == "api" and any(p.name == "file" for p in info.params)
    if passes_file:
        outputs.append(
            Port(
                "file",
                PortType.IFC_FILE,
                description="The same model, after the change",
                # one model in -> one model out, even when the node ran per item
                passthrough=True,
            )
        )

    func = info.func

    def run(self: Node, **kwargs: Any) -> dict[str, Any]:
        # Leave out empty optional inputs so IfcOpenShell uses its own defaults.
        call_args = {k: v for k, v in kwargs.items() if v is not None}
        result = _normalise(func(**call_args))
        out: dict[str, Any] = {"result": result}
        if passes_file:
            out["file"] = kwargs.get("file")
        return out

    attrs = {
        "type_id": f"{info.package}.{info.module}.{info.name}",
        "label": info.name.replace("_", " ").title(),
        "category": f"IfcOpenShell {info.package} / {info.module}",
        "description": f"{info.summary}\n\n{info.qualified_name}".strip(),
        "docs_url": f"{DOCS_BASE}/{info.package}/{info.module}/index.html",
        "inputs": inputs,
        "outputs": outputs,
        # api functions change the model, so they must never come from the cache.
        "has_side_effects": info.package == "api",
        "run": run,
        "__module__": __name__,
        "__doc__": info.summary,
    }
    class_name = "".join(part.title() for part in (info.package, info.module, info.name))
    return type(class_name.replace("_", ""), (Node,), attrs)


def _normalise(value: Any) -> Any:
    """Turn sets and generators into lists so the list nodes can work with them."""
    if isinstance(value, set | frozenset):
        return sorted(value, key=_sort_key)
    if isinstance(value, Iterator):
        return list(value)
    return value


def _sort_key(value: Any) -> Any:
    """Stable sort key: IFC entities by step id, everything else as text."""
    return value.id() if hasattr(value, "id") and callable(value.id) else str(value)


def register_generated_nodes(
    registry: NodeRegistry,
    functions: Callable[[], Iterator[FunctionInfo]] = iter_all_functions,
) -> int:
    """Register one node per IfcOpenShell function. Returns how many were added."""
    added = 0
    for info in functions():
        try:
            node_cls = node_class_from_function(info)
            if node_cls.type_id in registry:
                continue
            registry.register(node_cls)
            added += 1
        except Exception:  # one odd function must not break all others
            logger.warning("Could not create a node for %s", info.qualified_name, exc_info=True)
    logger.info("Generated %d IfcOpenShell nodes", added)
    return added


__all__ = ["node_class_from_function", "register_generated_nodes"]
