# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Wizard recipes: ready-made graphs for common tasks, filled in from a few answers.

The recipes live in ``recipes/recipes.json`` (shared with the editor, which
shows their questions in the wizard). Each recipe has questions and a graph
template; values in the template may contain placeholders:

* ``"{{id}}"`` as the whole value: replaced by the answer as it is (number,
  true/false, a table ...),
* ``"... {{id}} ..."`` inside text: replaced by the answer as text,
* ``{{model}}`` is the chosen IFC file, ``{{stem}}`` its name without ".ifc".

The editor does the same in frontend/src/recipes.ts; keep both in sync.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

# In a source checkout (tests, CLI); the editor bundles the same file itself.
RECIPES_FILE = Path(__file__).resolve().parents[2] / "recipes" / "recipes.json"
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


def load_recipes(path: Path = RECIPES_FILE) -> list[dict[str, Any]]:
    """All recipes from the JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))["recipes"]


def answers_with_defaults(recipe: dict[str, Any], answers: dict[str, Any]) -> dict[str, Any]:
    """The given answers, completed with each question's default."""
    filled = {q["id"]: q.get("default") for q in recipe["questions"]}
    filled.update({k: v for k, v in answers.items() if v is not None})
    model = str(filled.get("model") or "model.ifc")
    filled["model"] = model
    filled["stem"] = re.sub(r"\.ifc(zip|xml)?$", "", model, flags=re.IGNORECASE)
    return filled


def _fill(value: Any, answers: dict[str, Any]) -> Any:
    if isinstance(value, str):
        whole = _PLACEHOLDER.fullmatch(value)
        if whole:
            return copy.deepcopy(answers.get(whole.group(1)))
        return _PLACEHOLDER.sub(lambda m: str(answers.get(m.group(1), "")), value)
    if isinstance(value, list):
        return [_fill(v, answers) for v in value]
    if isinstance(value, dict):
        return {k: _fill(v, answers) for k, v in value.items()}
    return value


def build_graph(recipe: dict[str, Any], answers: dict[str, Any]) -> dict[str, Any]:
    """The recipe's graph (graph file format) with all placeholders filled in."""
    filled = answers_with_defaults(recipe, answers)
    graph = copy.deepcopy(recipe["graph"])
    for node in graph["nodes"]:
        node["values"] = _fill(node.get("values", {}), filled)
    return graph
