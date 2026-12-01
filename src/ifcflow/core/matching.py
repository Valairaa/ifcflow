# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Automatic list handling ("longest list" matching, like Grasshopper).

Most nodes are written for ONE value per input (item access). When a list
arrives at such an input, the engine calls the node once per item and collects
the outputs into lists. Example for a node "a + b"::

    a = [1, 2, 3]      b = 10          ->  result = [11, 12, 13]
    a = [1, 2, 3]      b = [10, 20]    ->  result = [11, 22, 23]   (last b repeats)

Nested lists are handled recursively, so ``[[1, 2], [3]]`` keeps its
structure. This gives us Grasshopper-like data trees without a special class:
a "tree" is simply a nested list (see nodes/lists.py for Flatten / Graft).

Only Python ``list`` counts as a list. Tuples (e.g. coordinates ``(x, y, z)``)
are treated as a single value on purpose.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from typing import Any


def call_matched(
    run: Callable[..., dict[str, Any]],
    inputs: dict[str, Any],
    item_ports: Collection[str],
    output_names: Collection[str],
    passthrough: Collection[str] = (),
) -> dict[str, Any]:
    """Call ``run(**inputs)``, iterating over lists that arrive at item ports.

    Args:
        run: The node's run method.
        inputs: Input values by port name.
        item_ports: Names of inputs with item access (lists get iterated).
        output_names: Names of the node outputs (used to build result lists).
        passthrough: Outputs that hand on an input unchanged (e.g. the IFC
            file). If every iteration returned the very same object, the
            output stays ONE value instead of a list of copies.

    Returns:
        The outputs; each one is a list if iteration happened.
    """
    lists = {
        name: value
        for name, value in inputs.items()
        if name in item_ports and isinstance(value, list)
    }
    if not lists:
        return run(**inputs)

    results: dict[str, list[Any]] = {name: [] for name in output_names}
    # An empty list on any item input means "nothing to do" -> empty outputs.
    if any(len(value) == 0 for value in lists.values()):
        return results

    longest = max(len(value) for value in lists.values())
    for index in range(longest):
        call_inputs = dict(inputs)
        for name, value in lists.items():
            # Shorter lists repeat their last item ("longest list" rule).
            call_inputs[name] = value[min(index, len(value) - 1)]
        # Recursion handles nested lists (data trees).
        outputs = call_matched(run, call_inputs, item_ports, output_names, passthrough)
        for name in output_names:
            results[name].append(outputs.get(name))

    collapsed: dict[str, Any] = dict(results)
    for name in passthrough:
        values = results.get(name, [])
        if values and all(v is values[0] for v in values):
            collapsed[name] = values[0]
    return collapsed
