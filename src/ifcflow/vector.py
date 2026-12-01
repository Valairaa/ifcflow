# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""3D vectors and points (metres, world coordinates).

A :class:`Vector` is a tuple ``(x, y, z)``. Being a tuple matters: the
engine iterates over Python *lists* only (see core/matching.py), so a vector
always travels as ONE value, and a list of vectors as a list.

Values typed into the editor arrive as text ("0, 0, 1") or as a list
``[0, 0, 1]``; :func:`as_vector` accepts both.
"""

from __future__ import annotations

import math
import re
from typing import Any, NamedTuple

import numpy as np


class Vector(NamedTuple):
    """A direction or a point in metres."""

    x: float
    y: float
    z: float

    @classmethod
    def of(cls, values: Any) -> Vector:
        x, y, z = (float(v) for v in values)
        return cls(x, y, z)

    def array(self) -> np.ndarray:
        return np.array(self, dtype=float)

    @property
    def length(self) -> float:
        return float(np.linalg.norm(self.array()))

    def __add__(self, other: Any) -> Vector:  # type: ignore[override]
        return Vector.of(self.array() + as_vector(other).array())

    def __sub__(self, other: Any) -> Vector:
        return Vector.of(self.array() - as_vector(other).array())

    def scaled(self, factor: float) -> Vector:
        return Vector.of(self.array() * float(factor))

    def unit(self) -> Vector:
        length = self.length
        if length == 0:
            raise ValueError("A zero vector (0, 0, 0) has no direction")
        return self.scaled(1 / length)

    def dot(self, other: Any) -> float:
        return float(np.dot(self.array(), as_vector(other).array()))

    def cross(self, other: Any) -> Vector:
        return Vector.of(np.cross(self.array(), as_vector(other).array()))

    def angle(self, other: Any) -> float:
        """Angle between the two directions in degrees (0 to 180)."""
        b = as_vector(other)
        if self.length == 0 or b.length == 0:
            raise ValueError("A zero vector (0, 0, 0) has no direction")
        cos = self.dot(b) / (self.length * b.length)
        return math.degrees(math.acos(max(-1.0, min(1.0, cos))))

    def rotated(self, axis: Any, degrees: float) -> Vector:
        """Turn around ``axis`` (through the origin) by ``degrees``, anticlockwise."""
        k = as_vector(axis).unit().array()
        v = self.array()
        a = math.radians(float(degrees))
        # Rodrigues' rotation formula
        turned = (
            v * math.cos(a) + np.cross(k, v) * math.sin(a) + k * np.dot(k, v) * (1 - math.cos(a))
        )
        return Vector.of(turned)

    def rounded(self, digits: int = 9) -> Vector:
        return Vector(*(round(c, digits) + 0.0 for c in self))  # + 0.0: no "-0.0"

    def to_json(self) -> dict[str, Any]:
        x, y, z = self.rounded()
        return {"kind": "vector", "x": x, "y": y, "z": z}


_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def as_vector(value: Any) -> Vector:
    """A vector from a Vector, (x, y, z), [x, y, z], {"x":..} or text like "0, 0, 1"."""
    if isinstance(value, Vector):
        return value
    if isinstance(value, str):
        numbers = _NUMBER.findall(value)
        if len(numbers) != 3:
            raise ValueError(f"A vector needs 3 numbers (x, y, z), got '{value}'")
        return Vector.of(numbers)
    if isinstance(value, dict):
        return Vector.of(value[k] for k in ("x", "y", "z"))
    if isinstance(value, tuple | list | np.ndarray) and len(value) == 3:
        return Vector.of(value)
    raise ValueError(f"Not a vector: {value!r} (expected x, y, z)")


__all__ = ["Vector", "as_vector"]
