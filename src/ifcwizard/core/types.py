# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Port data types.

Every input and output of a node ("port") has a type. The type decides:

* which ports may be connected (see :func:`is_compatible`),
* which colour the port and the wire get in the editor (see :data:`PORT_COLORS`).
"""

from __future__ import annotations

import re
from enum import StrEnum


class PortType(StrEnum):
    """The kinds of data that can flow along a wire."""

    ANY = "any"  # accepts everything (like Grasshopper's "Generic Data")
    IFC_FILE = "ifc_file"  # an opened ifcopenshell.file
    ELEMENT = "element"  # one IFC entity (wall, pset, material, ...)
    STRING = "string"
    NUMBER = "number"  # int or float
    BOOLEAN = "boolean"
    DICT = "dict"  # e.g. a property set as {"Name": value}
    GEOMETRY = "geometry"  # a 3D shape (triangle mesh in metres, see ifcwizard/mesh.py)
    VECTOR = "vector"  # a direction or point (x, y, z) in metres, see ifcwizard/vector.py


class Access(StrEnum):
    """How a node input wants its data (same idea as in Grasshopper).

    ITEM: the node handles ONE value. If a list arrives, the engine runs the
          node once per item automatically (see core/matching.py).
    LIST: the node handles the WHOLE list at once (e.g. "list length").
    """

    ITEM = "item"
    LIST = "list"


# Colours used by the editor (frontend reads them via the /api/nodes endpoint).
PORT_COLORS: dict[PortType, str] = {
    PortType.ANY: "#9e9e9e",
    PortType.IFC_FILE: "#e53935",
    PortType.ELEMENT: "#fb8c00",
    PortType.STRING: "#43a047",
    PortType.NUMBER: "#1e88e5",
    PortType.BOOLEAN: "#8e24aa",
    PortType.DICT: "#00897b",
    PortType.GEOMETRY: "#00acc1",
    PortType.VECTOR: "#f9a825",
}


def is_compatible(source: PortType, target: PortType) -> bool:
    """Return True if an output of type ``source`` may connect to an input of type ``target``."""
    if PortType.ANY in (source, target):
        return True
    if source == target:
        return True
    # Numbers and booleans can be shown as text, so allow them into string inputs.
    return target == PortType.STRING and source in (PortType.NUMBER, PortType.BOOLEAN)


# --- Mapping Python type hints to port types ---------------------------------

_LIST_HINT = re.compile(r"(list|Sequence|Iterable|tuple|set)\[|ndarray|NDArray")
_LITERAL = re.compile(r"Literal\[(.*?)\]")


def port_type_from_hint(hint: str) -> tuple[PortType, Access]:
    """Guess port type and access from a type hint written as text.

    Examples::

        "file"                       -> (IFC_FILE, ITEM)
        "list[entity_instance]"      -> (ELEMENT,  LIST)
        "Optional[str]"              -> (STRING,   ITEM)
    """
    access = Access.LIST if _LIST_HINT.search(hint) else Access.ITEM
    # Order matters: check the most specific types first.
    if re.search(r"\bfile\b", hint):
        return PortType.IFC_FILE, access
    if access == Access.ITEM and re.search(r"\bdict\b", hint):
        # before "str": "dict[str, Any]" contains the word str
        return PortType.DICT, access
    if "entity_instance" in hint or "entity" == hint:
        return PortType.ELEMENT, access
    if access == Access.LIST:
        # Lists of numbers, vectors, matrices, ... are passed through as "any".
        return PortType.ANY, access
    if re.search(r"\bbool\b", hint):
        return PortType.BOOLEAN, access
    if re.search(r"\b(float|int)\b", hint):
        return PortType.NUMBER, access
    if re.search(r"\bstr\b", hint) or "Literal[" in hint:
        return PortType.STRING, access
    return PortType.ANY, access


def literal_options(hint: str) -> list[str] | None:
    """Extract the allowed values of a ``Literal[...]`` hint (shown as a dropdown)."""
    match = _LITERAL.search(hint)
    if not match:
        return None
    return [part.strip().strip("'\"") for part in match.group(1).split(",")]
