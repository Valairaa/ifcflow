# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The IFC text of a model for the browser's 3D engine (IFClite), as cheaply as possible.

The editor's 3D view computes the triangles in the browser with IFClite,
which reads IFC text. Writing a big model to text costs seconds, so for a
model that was opened from a file and whose geometry hasn't changed since,
the browser is told the file's NAME: its 3D engine got the file when it was
uploaded and computed the triangles meanwhile (in parallel to Python).
Property edits don't count as changes (they don't alter the 3D view); see
:func:`geometry_fingerprint`.
"""

from __future__ import annotations

import weakref
from pathlib import Path

import ifcopenshell

# Classes whose number changes when nodes add, remove, move or reshape elements.
_GEOMETRY_CLASSES = ("IfcProduct", "IfcObjectPlacement", "IfcRepresentation", "IfcRelVoidsElement")


def geometry_fingerprint(file: ifcopenshell.file) -> tuple[int, ...]:
    """Counts that change when the 3D view of the model changes.

    Editing nodes create new placements and representations (IfcOpenShell's
    API never overwrites shared ones), add or remove products and openings.
    Changing only properties or names keeps the fingerprint.
    """
    return tuple(len(file.by_type(cls)) for cls in _GEOMETRY_CLASSES)


class _Source:
    def __init__(self, file: ifcopenshell.file, path: Path) -> None:
        self.file = weakref.ref(file)
        self.path = path
        stat = path.stat()
        self.stamp = (stat.st_size, stat.st_mtime_ns)
        self.fingerprint = geometry_fingerprint(file)


_sources: dict[int, _Source] = {}


def remember(file: ifcopenshell.file, path: Path) -> None:
    """Note that ``file`` was just opened from ``path`` (called by Load IFC)."""
    for key in [k for k, s in _sources.items() if s.file() is None]:
        del _sources[key]  # models that are gone
    _sources[id(file)] = _Source(file, path)


def source_file(file: ifcopenshell.file, fingerprint: tuple[int, ...] | None = None) -> Path | None:
    """The file the model was opened from, if its bytes still are the model's IFC text.

    That is the case while the file on disk is unchanged and the model's
    geometry hasn't changed since (see :func:`geometry_fingerprint`; pass it
    if you have it, it costs a moment for big models).
    """
    source = _sources.get(id(file))
    if source is None or source.file() is not file:
        return None
    try:
        stat = source.path.stat()
    except OSError:
        return None
    if (stat.st_size, stat.st_mtime_ns) != source.stamp:
        return None
    if fingerprint is None:
        fingerprint = geometry_fingerprint(file)
    return source.path if fingerprint == source.fingerprint else None


def ifc_bytes(file: ifcopenshell.file) -> bytes:
    """The model as IFC text: its file's bytes if still valid, else written anew."""
    path = source_file(file)
    return path.read_bytes() if path is not None else file.to_string().encode("utf-8")


__all__ = ["geometry_fingerprint", "ifc_bytes", "remember", "source_file"]
