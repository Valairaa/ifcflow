# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Discover functions in IfcOpenShell by reading their signatures and docstrings.

This module only *inspects* IfcOpenShell at runtime (like ``help()`` would).
It does not copy any IfcOpenShell code, so there is no licensing issue.

It is used by two things:

* ``nodes/generated.py`` turns every discovered function into a node.
* ``tools/inventory_ifcopenshell.py`` writes a coverage checklist (docs/).
"""

from __future__ import annotations

import contextlib
import importlib
import inspect
import io
import logging
import pkgutil
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

# util modules that are internal tools, need extra dependencies or are not
# useful as nodes. Everything else in ifcopenshell.util is scanned.
SKIPPED_UTIL_MODULES = {
    "brick",  # needs rdflib
    "doc",  # documentation lookup, very slow to import
    "generate_pset_templates",
    "ifc4x3dev_scrape_data_for_docs",
    "profiler",
    "mvd_info",
}


@dataclass
class ParamInfo:
    """One parameter of an IfcOpenShell function."""

    name: str
    annotation: str  # type hint as text, e.g. "Optional[str]"
    has_default: bool
    default: Any = None
    doc: str = ""  # its ":param name:" text, e.g. "The IfcGeometricRepresentationContext ..."


@dataclass
class FunctionInfo:
    """Everything we need to know about a function to build a node from it."""

    package: str  # "api" or "util"
    module: str  # e.g. "pset"
    name: str  # e.g. "edit_pset"
    func: Callable[..., Any]
    summary: str  # first paragraph of the docstring
    params: list[ParamInfo] = field(default_factory=list)
    return_annotation: str = ""
    return_doc: str = ""  # the ":return:" text, e.g. "IfcShapeRepresentation."

    @property
    def qualified_name(self) -> str:
        """Full dotted path, e.g. ``ifcopenshell.api.pset.edit_pset``."""
        return f"ifcopenshell.{self.package}.{self.module}.{self.name}"


def _annotation_to_text(annotation: Any) -> str:
    """Turn a type hint into readable text, shortening long module paths."""
    if annotation is inspect.Parameter.empty:
        return ""
    text = annotation if isinstance(annotation, str) else inspect.formatannotation(annotation)
    return (
        text.replace("ifcopenshell.ifcopenshell_wrapper.", "")
        .replace("ifcopenshell.entity_instance.", "")
        .replace("ifcopenshell.file.", "")
        .replace("typing.", "")
    )


def _summary(func: Callable[..., Any]) -> str:
    """Return the first paragraph of a docstring (or an empty string)."""
    doc = inspect.getdoc(func) or ""
    return doc.split("\n\n", 1)[0].replace("\n", " ").strip()


def param_docs(doc: str) -> dict[str, str]:
    """The ``:param name:`` texts of a docstring (``"return"`` for ``:return:``)."""
    found: dict[str, str] = {}
    current = None
    for line in doc.splitlines():
        field_match = re.match(r"\s*:(param\s+(\w+)|returns?):(.*)", line)
        if field_match:
            current = field_match.group(2) or "return"
            found[current] = field_match.group(3).strip()
        elif current and line.startswith((" ", "\t")) and line.strip():
            found[current] += " " + line.strip()  # continued on the next line
        else:
            current = None
    return found


def describe_function(
    package: str, module: str, name: str, func: Callable[..., Any]
) -> FunctionInfo | None:
    """Build a :class:`FunctionInfo`, or return ``None`` if it can't be inspected."""
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        return None
    docs = param_docs(inspect.getdoc(func) or "")
    params = [
        ParamInfo(
            name=p.name,
            annotation=_annotation_to_text(p.annotation),
            has_default=p.default is not inspect.Parameter.empty,
            default=None if p.default is inspect.Parameter.empty else p.default,
            doc=docs.get(p.name, ""),
        )
        for p in signature.parameters.values()
        # *args / **kwargs can't be shown as ports
        if p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD)
    ]
    return FunctionInfo(
        package=package,
        module=module,
        name=name,
        func=func,
        summary=_summary(func),
        params=params,
        return_annotation=_annotation_to_text(signature.return_annotation),
        return_doc=docs.get("return", ""),
    )


def _quiet_import(name: str) -> Any:
    """Import a module, sending anything it prints to the log instead of stdout.

    Some IfcOpenShell modules print notes (e.g. about missing optional
    packages) on import. That would break ``ifcwizard run`` JSON output.
    """
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        module = importlib.import_module(name)
    if buffer.getvalue().strip():
        logger.info("%s: %s", name, buffer.getvalue().strip())
    return module


def iter_api_functions() -> Iterator[FunctionInfo]:
    """Yield every public function of ``ifcopenshell.api.<module>``.

    Each api module lists its functions in ``__all__``, so we rely on that.
    """
    import ifcopenshell.api

    for module_info in sorted(
        pkgutil.iter_modules(ifcopenshell.api.__path__), key=lambda m: m.name
    ):
        if not module_info.ispkg:
            continue
        try:
            module = _quiet_import(f"ifcopenshell.api.{module_info.name}")
        except Exception:  # one broken module must not stop the scan
            logger.warning("Could not import ifcopenshell.api.%s", module_info.name, exc_info=True)
            continue
        for name in getattr(module, "__all__", []):
            func = getattr(module, name, None)
            if callable(func) and not inspect.isclass(func):
                info = describe_function("api", module_info.name, name, func)
                if info:
                    yield info


def iter_util_functions() -> Iterator[FunctionInfo]:
    """Yield public top-level functions defined in ``ifcopenshell.util.<module>``."""
    import ifcopenshell.util

    for module_info in sorted(
        pkgutil.iter_modules(ifcopenshell.util.__path__), key=lambda m: m.name
    ):
        if module_info.name in SKIPPED_UTIL_MODULES:
            continue
        full_name = f"ifcopenshell.util.{module_info.name}"
        try:
            module = _quiet_import(full_name)
        except Exception:  # optional dependencies may be missing
            logger.info("Skipping %s (import failed)", full_name)
            continue
        for name, func in inspect.getmembers(module, inspect.isfunction):
            # Only functions *defined* in this module (not imported helpers)
            if name.startswith("_") or func.__module__ != full_name:
                continue
            info = describe_function("util", module_info.name, name, func)
            if info:
                yield info


def iter_all_functions() -> Iterator[FunctionInfo]:
    """Yield all api functions, then all util functions."""
    yield from iter_api_functions()
    yield from iter_util_functions()
