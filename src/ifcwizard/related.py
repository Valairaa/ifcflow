# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Which nodes fit before and after a node, for all ~770 nodes.

The editor shows them as "What next?" and "What comes before?" (see
docs/GUIDED_BUILDING.md). recipes/guide.json curates the next steps of the
core nodes; this module covers every node, including the ones generated from
IfcOpenShell, where the port types alone say little: 650 inputs take an
"element". So two ports fit when they carry the same *thing*:

* the same noun: an input ``representation`` and the result of
  ``add_wall_representation``; an input ``context`` and ``add_context``.
  IFC classes in IfcOpenShell's docstrings count too
  (``:param context: The IfcGeometricRepresentationContext`` -> context).

On a tie, what lies close comes first: the same IfcOpenShell module, the core
nodes of guide.json, then nodes that need few other inputs themselves.

Computed once when the web wheel is built (tools/build_web_wheel.py writes
``related.json``), so the browser does no work for it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from ifcwizard.core.node import Node, Port
from ifcwizard.core.types import PortType, is_compatible

MAX_BEFORE = 5  # per input: enough to choose, few enough to read
MAX_NEXT = 6
# Values typed into a field (text, numbers) or the model (always wired from
# upstream) are no "thing" to suggest a node for.
NOT_SUGGESTED = {PortType.IFC_FILE, PortType.STRING, PortType.NUMBER, PortType.BOOLEAN}
# Rare types: a match of the type alone is meaningful.
SPECIFIC_TYPES = {PortType.GEOMETRY, PortType.VECTOR, PortType.DICT}
# Nouns for "any element": they all fit each other.
GENERIC = {"element", "product", "entity", "object", "instance", "occurrence"}
# Different words for the same thing: table rows; storeys and buildings hold elements.
SAME_AS = {"row": "table", "storey": "container", "structure": "container", "space": "container"}
# Functions whose result is what their name says (add_context -> a context);
# assign_container instead returns a relationship, not a container.
GIVES_WHAT_IT_SAYS = {"add", "create", "get", "copy", "map", "duplicate", "generate", "make"}
# "any" ports of IfcOpenShell are flags, unions or hints; only tables are worth a suggestion.
ANY_NOUNS = {"table"}
# Words that say nothing about the thing ("relating_type" is a "type").
FILLER = {"the", "ifc", "new", "relating", "related", "result", "to", "of", "by", "from"}

SCORE_NOUN = 2  # the same thing, e.g. "context"
SCORE_LOOSE = 1  # any element to any element, or a rare type


@dataclass(frozen=True)
class Link:
    """A wire from ``source.output`` to ``target.input``."""

    source: str
    output: str
    target: str
    input: str
    score: int
    passes_on: bool  # the source hands on what it takes: no good "before"


@dataclass(frozen=True)
class _End:
    """One port, prepared once (the nouns cost a regex)."""

    node: type[Node]
    port: Port
    nouns: frozenset[str]


def _singular(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("sses"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def _noun(name: str) -> str | None:
    """The thing a name stands for: its last real word ("parent_alignment" -> alignment)."""
    words = [w.lower() for w in re.split(r"_|(?<=[a-z])(?=[A-Z])", name) if w]
    words = [_singular(w) for w in words if w not in FILLER and len(w) > 2]
    if not words:
        return None
    noun = SAME_AS.get(words[-1], words[-1])
    return "element" if noun in GENERIC else noun


def _end(node: type[Node], port: Port, output: bool) -> _End:
    names = [port.name]
    if output and port.name == "result":
        # add_wall_representation -> a representation (but assign_... -> a relationship)
        verb, _, thing = node.type_id.rsplit(".", 1)[-1].partition("_")
        names = [thing] if verb in GIVES_WHAT_IT_SAYS else []
    # IfcShapeRepresentation -> representation; relationships (IfcRel...) are no things
    names += [c[3:] for c in port.ifc_classes if not c.startswith("IfcRel")]
    nouns = frozenset(n for n in map(_noun, names) if n)
    if port.type == PortType.ANY:
        nouns &= ANY_NOUNS
    return _End(node, port, nouns)


def _fits(out: _End, inp: _End) -> int:
    if not is_compatible(out.port.type, inp.port.type):
        return 0
    shared = out.nouns & inp.nouns
    if shared - {"element"}:
        return SCORE_NOUN
    same_rare = out.port.type == inp.port.type and out.port.type in SPECIFIC_TYPES
    return SCORE_LOOSE if shared or same_rare else 0


def score(source: type[Node], out: Port, target: type[Node], inp: Port) -> int:
    """How well ``source.out`` fits ``target.inp`` (0: not a useful suggestion)."""
    if out.type in NOT_SUGGESTED or inp.type in NOT_SUGGESTED:
        return 0
    return _fits(_end(source, out, True), _end(target, inp, False))


def _needs(node: type[Node]) -> int:
    """How many inputs a node needs wired itself (an easy step has none)."""
    return sum(1 for p in node.inputs if not p.optional and p.type not in NOT_SUGGESTED)


def _links(nodes: list[type[Node]]) -> list[Link]:
    outs = [_end(n, p, True) for n in nodes for p in n.outputs if p.type not in NOT_SUGGESTED]
    # inputs with a widget (a table, code, a file) are typed in, not wired
    ins = [
        _end(n, p, False)
        for n in nodes
        for p in n.inputs
        if p.type not in NOT_SUGGESTED and not p.widget
    ]
    links = []
    for out in outs:
        passes_on = any(p.name == out.port.name for p in out.node.inputs)
        for inp in ins:
            if inp.node is not out.node and (fit := _fits(out, inp)):
                links.append(
                    Link(
                        out.node.type_id,
                        out.port.name,
                        inp.node.type_id,
                        inp.port.name,
                        fit,
                        passes_on,
                    )
                )
    return links


def related(nodes: Iterable[type[Node]], core: set[str]) -> dict[str, dict[str, object]]:
    """Per node: ``next`` [[type, output, input], ...] and ``before`` {input: [[type, output]]}.

    ``core``: the nodes curated in recipes/guide.json, preferred on ties; after
    them nodes of the same IfcOpenShell module, then hand-written ones.
    """
    nodes = list(nodes)
    by_id = {n.type_id: n for n in nodes}

    def rank(other: str, node: type[Node]) -> tuple[bool, bool, int, bool, str]:
        partner = by_id[other]
        return (
            partner.category != node.category,
            other not in core,
            _needs(partner),
            other.startswith(("api.", "util.")),
            other,
        )

    after: dict[str, list[Link]] = {}
    before: dict[tuple[str, str], list[Link]] = {}
    for link in _links(nodes):
        after.setdefault(link.source, []).append(link)
        if not link.passes_on:
            before.setdefault((link.target, link.input), []).append(link)

    result: dict[str, dict[str, object]] = {}
    for node in nodes:
        next_steps: list[list[str]] = []
        for link in sorted(
            after.get(node.type_id, []), key=lambda k: (-k.score, *rank(k.target, node))
        ):
            if len(next_steps) == MAX_NEXT:
                break
            if all(step[0] != link.target for step in next_steps):
                next_steps.append([link.target, link.output, link.input])
        sources = {}
        for inp in node.inputs:
            found = sorted(
                before.get((node.type_id, inp.name), []),
                key=lambda k: (-k.score, *rank(k.source, node)),
            )
            if found:
                sources[inp.name] = [[k.source, k.output] for k in found[:MAX_BEFORE]]
        if next_steps or sources:
            result[node.type_id] = {"next": next_steps, "before": sources}
    return result
