# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The IFC text of a model for the browser's 3D engine (IFClite), as cheaply as possible.

The editor's 3D view computes the triangles in the browser with IFClite,
which reads IFC text. Writing a big model to text costs seconds, so a model
that was opened from a file and whose geometry hasn't changed since is sent
as that file's bytes. Property edits don't count as changes (they don't
alter the 3D view); see :func:`geometry_fingerprint`.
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


def ifc_bytes(file: ifcopenshell.file) -> bytes:
    """The model as IFC text: its file's bytes if still valid, else written anew."""
    source = _sources.get(id(file))
    if source is not None and source.file() is file:
        try:
            stat = source.path.stat()
            unchanged_file = (stat.st_size, stat.st_mtime_ns) == source.stamp
        except OSError:
            unchanged_file = False
        if unchanged_file and geometry_fingerprint(file) == source.fingerprint:
            return source.path.read_bytes()
    return file.to_string().encode("utf-8")


__all__ = ["geometry_fingerprint", "ifc_bytes", "remember"]
