# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Take back a run's edits, instead of opening the model again.

Nodes like Set Property change the loaded model in place, so the next run
must start from the model as it was opened (see engine.fresh_nodes). Opening
it again costs 17 s for a 132 MB model in the browser, after every changed
value. Instead the run records its edits (IfcOpenShell's transactions) and
the next run takes them back: well under a second for usual edits.

Taking back is not always cheaper: IfcOpenShell removes new entities one by
one, slower the more there are (ZEGA: 3 000 changes 0.4 s, 14 000 changes 8 s,
opening 5 s). A run that changes more than MAX_OPERATIONS stops recording, and
the next run opens the model again as before. After taking back, everything
the run touched is compared with how it was; if anything differs (IfcOpenShell
skips values it can't restore), the model is opened again too.

Only duck typing on the model (``begin_transaction``, ``transaction``), so the
core stays free of IfcOpenShell.
"""

from __future__ import annotations

import logging
import weakref
from typing import Any

logger = logging.getLogger(__name__)

MAX_OPERATIONS = 5_000  # creates, edits and deletes; beyond it opening again is faster

# Models whose edits were too many to record: they can only be opened again.
_unrecorded: weakref.WeakSet[Any] = weakref.WeakSet()
# Counts how often a model object was taken back: the same object, another state.
_revisions: weakref.WeakKeyDictionary[Any, int] = weakref.WeakKeyDictionary()


def models_in(outputs: dict[str, Any]) -> list[Any]:
    """The models among a node's outputs (directly or in a list)."""
    found = []
    for value in outputs.values():
        for item in value if isinstance(value, list) else [value]:
            if hasattr(item, "begin_transaction") and not any(item is f for f in found):
                found.append(item)
    return found


def record(model: Any, opened: bool) -> None:
    """Record the edits of this run (``opened``: the model was just opened or made)."""
    if opened:
        _unrecorded.discard(model)
        model.transaction = None
    if model.transaction is None and model not in _unrecorded:
        model.begin_transaction()


def limit(model: Any) -> None:
    """Stop recording a model with too many edits (called after each node)."""
    transaction = model.transaction
    if transaction is not None and len(transaction.operations) > MAX_OPERATIONS:
        model.transaction = None
        _unrecorded.add(model)


def is_edited(model: Any) -> bool:
    transaction = model.transaction
    return model in _unrecorded or bool(transaction is not None and transaction.operations)


def restore(model: Any) -> bool:
    """Take back the recorded edits. False: the model must be opened again."""
    if model in _unrecorded:
        return False
    transaction = model.transaction
    if transaction is None:
        return True
    model.transaction = None  # taking back is not recorded itself
    try:
        transaction.rollback()
    except Exception:
        logger.warning("Could not take back the edits, opening the model again", exc_info=True)
        return False
    if not _as_before(model, transaction):
        logger.warning("Taking back the edits left differences, opening the model again")
        return False
    _revisions[model] = revision(model) + 1
    return True


def revision(model: Any) -> int:
    """How often the model was taken back (part of its key in the 3D view)."""
    return _revisions.get(model, 0)


def _as_before(model: Any, transaction: Any) -> bool:
    """Is every entity the run touched as it was before? (Cost: the number of edits.)"""
    created: set[int] = set()
    checked: set[tuple[int, int | None]] = set()
    for operation in transaction.operations:
        action = operation["action"]
        if action == "create":
            created.add(operation["value"]["id"])
        elif action == "delete":
            entity_id = operation["value"]["id"]
            if entity_id in created or (entity_id, None) in checked:
                continue
            checked.add((entity_id, None))
            entity = _entity(model, entity_id)
            if entity is None or entity.is_a() != operation["value"]["type"]:
                return False
        elif action == "edit":
            entity_id, index = operation["id"], operation["index"]
            if entity_id in created or (entity_id, index) in checked:
                continue
            checked.add((entity_id, index))  # the first edit has the value from before
            entity = _entity(model, entity_id)
            if entity is None:
                return False
            if transaction.serialise_value(entity, entity[index]) != operation["old"]:
                return False
    return all(_entity(model, entity_id) is None for entity_id in created)


def _entity(model: Any, entity_id: int) -> Any:
    try:
        return model.by_id(entity_id)
    except RuntimeError:
        return None
