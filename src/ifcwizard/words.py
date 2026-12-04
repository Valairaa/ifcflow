# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Everyday words for IFC classes, so people can type "Decken" or "doors".

The words live in ``words.json`` next to this module (German, English,
French; shared with the editor's story sentences and suggestions).
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

WORDS_FILE = Path(__file__).with_name("words.json")


@cache
def _word_to_class() -> dict[str, str]:
    data = json.loads(WORDS_FILE.read_text(encoding="utf-8"))
    return {
        word.casefold(): ifc_class
        for ifc_class, languages in data["classes"].items()
        for words in languages.values()
        for word in words
    }


def class_for(word: str) -> str | None:
    """The IFC class an everyday word means ("Wände" -> "IfcWall"), or None."""
    return _word_to_class().get(word.strip().casefold())


def to_query(query: str) -> str:
    """A selector query with everyday words replaced by IFC classes.

    Only whole comma-separated parts that are known words are replaced, so
    "Wände, Pset_WallCommon.IsExternal=TRUE" becomes
    "IfcWall, Pset_WallCommon.IsExternal=TRUE"; real selector syntax stays.
    """
    parts = query.split(",")
    return ",".join(
        f"{' ' if part.startswith(' ') else ''}{found}" if (found := class_for(part)) else part
        for part in parts
    )


__all__ = ["class_for", "to_query"]
