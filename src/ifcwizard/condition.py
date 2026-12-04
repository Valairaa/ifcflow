# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Conditions written as a sentence, e.g. for the node "Filter Elements"::

    IsExternal = wahr und Volumen > 2 oder Name enthält "Aussen"
    Pset_WallCommon.FireRating = "EI60" and not LoadBearing
    (Klasse = IfcWall oder Klasse = IfcSlab) und Geschoss = EG

Safe: the text is read by a small parser (tokens -> tree) and never run as
Python code, so a condition can't do anything but compare values.

Words (German / English / French, any case)::

    und and et &&        oder or ou ||        nicht not non !
    =  ==  !=  <>  ≠  <  <=  ≤  >  >=  ≥
    enthält contains contient          beginnt mit / starts with / commence par
    endet mit / ends with / finit par   ist leer / is empty / est vide
    ist nicht leer / is not empty
    wahr true vrai ja yes              falsch false faux nein no

Left of a comparison is a property of the element, right is a value:

* ``Name``, ``Description``, ``ObjectType``, ``Tag``, ... (IFC attributes)
* ``Klasse`` / ``Class`` (IfcWall, ...), ``Typ`` / ``Type`` (type name),
  ``Geschoss`` / ``Storey``, ``Material``
* ``Klassifikation`` / ``Classification`` (all codes, "eBKP-H C 2.1"),
  ``Klassifikation.eBKP-H`` (the code of one system)
* ``Pset_WallCommon.FireRating`` (property set + property, types included)
* ``FireRating`` (a property in any set)
* ``Volumen`` / ``Volume``, ``Fläche`` / ``Area``, ``Länge`` / ``Length``,
  ``Höhe`` / ``Height``, ``Breite`` / ``Width``: from the quantity sets, or
  measured from the shape (metres) when the model has no quantities
* names with spaces in square brackets: ``[Fire Rating] = EI30``

Text values may be quoted ("EI60") or not (EI60); comparisons of text
ignore upper / lower case. Missing properties are "empty": they are never
equal to a value, but ``ist leer`` is true for them.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import ifcopenshell
import ifcopenshell.util.classification
import ifcopenshell.util.element

# --- Words -----------------------------------------------------------------------------

AND = {"und", "and", "et", "&&", "&"}
OR = {"oder", "or", "ou", "||", "|"}
NOT = {"nicht", "not", "non", "!"}
TRUE = {"wahr", "true", "vrai", "ja", "yes", "oui"}
FALSE = {"falsch", "false", "faux", "nein", "no"}
# multi-word operators first (longest match)
WORD_OPERATORS: list[tuple[tuple[str, ...], str]] = [
    (("ist", "nicht", "leer"), "not_empty"),
    (("is", "not", "empty"), "not_empty"),
    (("beginnt", "mit"), "starts"),
    (("starts", "with"), "starts"),
    (("commence", "par"), "starts"),
    (("endet", "mit"), "ends"),
    (("ends", "with"), "ends"),
    (("finit", "par"), "ends"),
    (("ist", "leer"), "empty"),
    (("is", "empty"), "empty"),
    (("est", "vide"), "empty"),
    (("enthält",), "contains"),
    (("enthaelt",), "contains"),
    (("contains",), "contains"),
    (("contient",), "contains"),
]
SYMBOLS = {
    "==": "=",
    "=": "=",
    "!=": "!=",
    "<>": "!=",
    "≠": "!=",
    "<=": "<=",
    "≤": "<=",
    ">=": ">=",
    "≥": ">=",
    "<": "<",
    ">": ">",
}
UNARY = {"empty", "not_empty"}

_TOKEN = re.compile(
    r"""\s*(?:
        (?P<string>"[^"]*"|'[^']*'|«[^»]*»|“[^”]*”)
      | (?P<bracket>\[[^\]]*\])
      | (?P<symbol>==|!=|<>|<=|>=|&&|\|\||[=<>≠≤≥()!&|])
      | (?P<number>-?\d+(?:[.,]\d+)?(?![\w.]))
      | (?P<word>[^\s"'«“()=<>!≠≤≥&|\[\]]+)
    )""",
    re.VERBOSE,
)


@dataclass
class Token:
    kind: str  # string, name, symbol, number, word
    text: str
    position: int


def tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    position = 0
    text = text.strip()
    while position < len(text):
        match = _TOKEN.match(text, position)
        if not match or match.end() == position:
            raise ConditionError(f"Unexpected character '{text[position]}'", position)
        kind = match.lastgroup or "word"
        value = match.group(kind)
        if kind == "string":
            tokens.append(Token("string", value[1:-1], match.start(kind)))
        elif kind == "bracket":
            tokens.append(Token("name", value[1:-1].strip(), match.start(kind)))
        else:
            tokens.append(Token(kind, value, match.start(kind)))
        position = match.end()
    return tokens


class ConditionError(ValueError):
    """The condition text can't be read; the message says where."""

    def __init__(self, message: str, position: int | None = None) -> None:
        where = f" (at character {position + 1})" if position is not None else ""
        super().__init__(f"Condition: {message}{where}")


# --- Parser: text -> tree ------------------------------------------------------------------
# tree nodes: ("or", a, b) ("and", a, b) ("not", a) ("cmp", name, op, value) ("is", name)


class _Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.i = 0

    def peek(self, offset: int = 0) -> Token | None:
        j = self.i + offset
        return self.tokens[j] if j < len(self.tokens) else None

    def lower(self, offset: int = 0) -> str:
        token = self.peek(offset)
        return token.text.lower() if token and token.kind in ("word", "symbol") else ""

    def parse(self) -> tuple:
        if not self.tokens:
            raise ConditionError("the condition is empty")
        tree = self.parse_or()
        if self.peek() is not None:
            token = self.peek()
            raise ConditionError(f"did not expect '{token.text}' here", token.position)
        return tree

    def parse_or(self) -> tuple:
        tree = self.parse_and()
        while self.lower() in OR:
            self.i += 1
            tree = ("or", tree, self.parse_and())
        return tree

    def parse_and(self) -> tuple:
        tree = self.parse_not()
        while self.lower() in AND:
            self.i += 1
            tree = ("and", tree, self.parse_not())
        return tree

    def parse_not(self) -> tuple:
        if self.lower() in NOT:
            self.i += 1
            return ("not", self.parse_not())
        if self.lower() == "(":
            start = self.peek()
            self.i += 1
            tree = self.parse_or()
            if self.lower() != ")":
                raise ConditionError("a ')' is missing", start.position)
            self.i += 1
            return tree
        return self.parse_comparison()

    def word_operator(self) -> str | None:
        for words, name in WORD_OPERATORS:
            if all(self.lower(k) == w for k, w in enumerate(words)):
                self.i += len(words)
                return name
        return None

    def parse_comparison(self) -> tuple:
        token = self.peek()
        if token is None:
            raise ConditionError("a property name is missing at the end")
        if token.kind not in ("word", "name", "string"):
            raise ConditionError(f"expected a property name, not '{token.text}'", token.position)
        self.i += 1
        name = token.text
        operator = self.word_operator()
        if operator is None and self.lower() in SYMBOLS:
            operator = SYMBOLS[self.lower()]
            self.i += 1
        if operator is None:
            return ("is", name)  # just a name: true when the value is "true"
        if operator in UNARY:
            return ("cmp", name, operator, None)
        value = self.peek()
        if value is None or value.kind == "symbol":
            raise ConditionError(f"a value is missing after '{operator}'", token.position)
        self.i += 1
        return ("cmp", name, operator, _literal(value))


def _literal(token: Token) -> Any:
    if token.kind == "string":
        return token.text
    if token.kind == "number":
        return float(token.text.replace(",", "."))
    lowered = token.text.lower()
    if lowered in TRUE:
        return True
    if lowered in FALSE:
        return False
    return token.text  # unquoted text, e.g. EI60 or IfcWall


def literal(text: Any) -> Any:
    """A typed value as the conditions read it: wahr/false -> bool, "2,5" -> 2.5."""
    if not isinstance(text, str):
        return text
    token = tokenize(text)
    if len(token) == 1 and token[0].kind in ("word", "number", "string"):
        return _literal(token[0])
    return text.strip()


def parse(text: str) -> tuple:
    """Read a condition; raises :class:`ConditionError` with a readable message."""
    return _Parser(tokenize(text)).parse()


# --- Values of an element --------------------------------------------------------------------

CLASS_NAMES = {"klasse", "class", "classe", "ifcclass", "ifc_class", "entity"}
TYPE_NAMES = {"typ", "type", "typename"}
STOREY_NAMES = {"geschoss", "storey", "étage", "etage", "container"}
MATERIAL_NAMES = {"material", "materials", "materialien", "matériau", "materiau"}
CLASSIFICATION_NAMES = {"klassifikation", "classification", "klassifizierung"}
# alias -> property names in quantity sets (first found wins) and how to measure it
QUANTITIES: dict[str, tuple[tuple[str, ...], str]] = {
    "volumen": (("NetVolume", "GrossVolume", "Volume"), "volume"),
    "volume": (("NetVolume", "GrossVolume", "Volume"), "volume"),
    "fläche": (("NetSideArea", "NetArea", "GrossSideArea", "GrossArea", "Area"), "area"),
    "flaeche": (("NetSideArea", "NetArea", "GrossSideArea", "GrossArea", "Area"), "area"),
    "area": (("NetSideArea", "NetArea", "GrossSideArea", "GrossArea", "Area"), "area"),
    "surface": (("NetSideArea", "NetArea", "GrossSideArea", "GrossArea", "Area"), "area"),
    "länge": (("Length",), "length"),
    "laenge": (("Length",), "length"),
    "length": (("Length",), "length"),
    "longueur": (("Length",), "length"),
    "höhe": (("Height",), "height"),
    "hoehe": (("Height",), "height"),
    "height": (("Height",), "height"),
    "hauteur": (("Height",), "height"),
    "breite": (("Width",), "width"),
    "width": (("Width",), "width"),
    "largeur": (("Width",), "width"),
}


class ElementValues:
    """Looks up the values a condition asks for, once per element (cached)."""

    def __init__(self, element: ifcopenshell.entity_instance) -> None:
        self.element = element
        self._psets: dict[str, dict[str, Any]] | None = None
        self._measured: dict[str, float] | None = None

    @property
    def psets(self) -> dict[str, dict[str, Any]]:
        if self._psets is None:
            self._psets = ifcopenshell.util.element.get_psets(self.element)
        return self._psets

    def measured(self, what: str) -> float | None:
        if self._measured is None:
            from ifcwizard import mesh

            shape = mesh.element_mesh(self.element)
            self._measured = {}
            if shape is not None:
                low, high = shape.minimum, shape.maximum
                size = [h - lo for lo, h in zip(low, high, strict=True)]
                self._measured = {
                    "volume": shape.volume,
                    "area": shape.area,
                    "length": max(size[0], size[1]),
                    "width": min(size[0], size[1]),
                    "height": size[2],
                }
        return self._measured.get(what)

    def classifications(self) -> list[tuple[str, str]]:
        """(system, code) of every classification reference, e.g. ("eBKP-H", "C 2.1")."""
        found = []
        for reference in ifcopenshell.util.classification.get_references(self.element):
            system = ifcopenshell.util.classification.get_classification(reference)
            # IFC2X3 names the code ItemReference, IFC4 Identification
            code = getattr(reference, "Identification", None) or getattr(
                reference, "ItemReference", None
            )
            found.append((getattr(system, "Name", None) or "", code or ""))
        return found

    def get(self, name: str) -> Any:
        element = self.element
        key = name.lower()
        if key in CLASS_NAMES:
            return element.is_a()
        if key in TYPE_NAMES:
            element_type = ifcopenshell.util.element.get_type(element)
            return element_type.Name if element_type else None
        if key in STOREY_NAMES:
            container = ifcopenshell.util.element.get_container(element)
            return container.Name if container else None
        if key in MATERIAL_NAMES:
            names = [
                m.Name
                for m in ifcopenshell.util.element.get_materials(element)
                if getattr(m, "Name", None)
            ]
            return ", ".join(names) or None
        if key in CLASSIFICATION_NAMES:
            return ", ".join(f"{system} {code}" for system, code in self.classifications()) or None
        if "." in name:
            pset, _, prop = name.partition(".")
            if pset.lower() in CLASSIFICATION_NAMES:  # "Klassifikation.eBKP-H"
                codes = [c for s, c in self.classifications() if s.lower() == prop.lower()]
                return ", ".join(codes) or None
            for pset_name, values in self.psets.items():
                if pset_name.lower() == pset.lower():
                    for prop_name, value in values.items():
                        if prop_name.lower() == prop.lower():
                            return value
            return None
        for index in range(len(element)):
            if element.attribute_name(index).lower() == key:
                value = element[index]
                return value if not isinstance(value, ifcopenshell.entity_instance) else None
        if key in QUANTITIES:
            names, measure = QUANTITIES[key]
            for wanted in names:
                for values in self.psets.values():
                    if values.get(wanted) is not None:
                        return values[wanted]
            return self.measured(measure)
        for values in self.psets.values():  # a property in any set
            for prop_name, value in values.items():
                if prop_name.lower() == key and prop_name != "id":
                    return value
        return None


# --- Evaluating --------------------------------------------------------------------------------


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip().replace(",", "."))
        except ValueError:
            return None
    return None


def _is_true(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in TRUE or value.strip().upper() == ".T."
    return bool(value)


def compare(actual: Any, operator: str, wanted: Any) -> bool:
    """One comparison, with the rules described at the top of this module."""
    empty = actual is None or (isinstance(actual, str) and actual.strip() == "")
    if operator == "empty":
        return empty
    if operator == "not_empty":
        return not empty
    if empty:
        return operator == "!="
    if isinstance(wanted, bool):
        same = _is_true(actual) == wanted
        if operator == "=":
            return same
        if operator == "!=":
            return not same
    a, w = _number(actual), _number(wanted)
    if operator in ("<", "<=", ">", ">=") and (a is None) != (w is None):
        return False  # "EI90" > 90: text and a number can't be ordered
    if a is not None and w is not None and operator in ("=", "!=", "<", "<=", ">", ">="):
        return {
            "=": abs(a - w) < 1e-9,
            "!=": abs(a - w) >= 1e-9,
            "<": a < w,
            "<=": a <= w + 1e-9,
            ">": a > w,
            ">=": a >= w - 1e-9,
        }[operator]
    text, other = str(actual).strip().lower(), str(wanted).strip().lower()
    if operator == "=":
        return text == other
    if operator == "!=":
        return text != other
    if operator == "contains":
        return other in text
    if operator == "starts":
        return text.startswith(other)
    if operator == "ends":
        return text.endswith(other)
    return {"<": text < other, "<=": text <= other, ">": text > other, ">=": text >= other}[
        operator
    ]


def evaluate(tree: tuple, lookup: Callable[[str], Any]) -> bool:
    """True / False for one element (``lookup(name)`` returns its values)."""
    kind = tree[0]
    if kind == "or":
        return evaluate(tree[1], lookup) or evaluate(tree[2], lookup)
    if kind == "and":
        return evaluate(tree[1], lookup) and evaluate(tree[2], lookup)
    if kind == "not":
        return not evaluate(tree[1], lookup)
    if kind == "is":
        return _is_true(lookup(tree[1]))
    _, name, operator, wanted = tree
    return compare(lookup(name), operator, wanted)


def matches(element: ifcopenshell.entity_instance, condition: str | tuple) -> bool:
    """Does the element fulfil the condition?"""
    tree = parse(condition) if isinstance(condition, str) else condition
    return evaluate(tree, ElementValues(element).get)


__all__ = [
    "ConditionError",
    "ElementValues",
    "compare",
    "evaluate",
    "literal",
    "matches",
    "parse",
]
