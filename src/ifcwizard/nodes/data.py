# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Import / export nodes and nodes that connect tables with IFC elements.

Typical workflow "Excel -> IFC"::

    Read Table (rooms.xlsx) ─┐
    Select Elements (IfcSpace) ─> Match Table ─> Table Column ("Area") ─> Set Property

Typical workflow "IFC -> Excel"::

    Select Elements ─> Elements to Table (properties) ─> Write Table (walls.xlsx)

Paths are relative to the workspace (see ifcwizard/workspace.py). In the
browser, written files appear in the editor's file list for download.
"""

from __future__ import annotations

import fnmatch
import json
from typing import Any

import ifcopenshell
import ifcopenshell.api.document
import ifcopenshell.util.element
import ifcopenshell.util.selector

from ifcwizard import tables
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.workspace import resolve, workspace_dir


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def element_value(element: ifcopenshell.entity_instance, key: str) -> Any:
    """Read an attribute (``"Name"``) or a property (``"Pset_WallCommon.FireRating"``)."""
    if "." in key:
        pset, prop = key.split(".", 1)
        return ifcopenshell.util.element.get_pset(element, pset, prop)
    return getattr(element, key, None)


# --- Import ---------------------------------------------------------------------


@register_node
class ReadTable(Node):
    type_id = "data.read_table"
    label = "Read Table"
    category = "Data / Import"
    description = "Reads a CSV, Excel (.xlsx) or JSON file. The first row is the header."
    file_inputs = ("path",)
    inputs = [
        Port(
            "path",
            PortType.STRING,
            description="CSV, Excel or JSON file (pick it with 📂)",
            widget="file",
            accept=".csv,.tsv,.txt,.xlsx,.xlsm,.json",
        ),
        Port("sheet", PortType.STRING, optional=True, description="Excel sheet (default: first)"),
        Port(
            "infer_types", PortType.BOOLEAN, default=True, description="'12' -> 12, 'TRUE' -> True"
        ),
    ]
    outputs = [Port("rows", PortType.ANY), Port("columns", PortType.STRING)]

    def run(self, path: str, sheet: str | None, infer_types: bool) -> dict[str, Any]:
        rows = tables.read_table(resolve(path), sheet=sheet or None, infer_types=infer_types)
        return {"rows": rows, "columns": tables.columns_of(rows)}


@register_node
class ReadJson(Node):
    type_id = "data.read_json"
    label = "Read JSON"
    category = "Data / Import"
    description = "Reads any JSON file."
    file_inputs = ("path",)
    inputs = [Port("path", PortType.STRING, widget="file", accept=".json")]
    outputs = [Port("data", PortType.ANY)]

    def run(self, path: str) -> dict[str, Any]:
        return {"data": json.loads(resolve(path).read_text(encoding="utf-8"))}


@register_node
class ListFiles(Node):
    type_id = "data.list_files"
    label = "Workspace Files"
    category = "Data / Import"
    description = "File names in the workspace that match a pattern, e.g. '*.pdf'."
    has_side_effects = True  # the folder content can change at any time
    inputs = [Port("pattern", PortType.STRING, default="*")]
    outputs = [Port("names", PortType.STRING), Port("count", PortType.NUMBER)]

    def run(self, pattern: str) -> dict[str, Any]:
        root = workspace_dir()
        names = sorted(
            p.name for p in root.iterdir() if p.is_file() and fnmatch.fnmatch(p.name, pattern)
        )
        return {"names": names, "count": len(names)}


# --- Tables -----------------------------------------------------------------------


@register_node
class TableInput(Node):
    """A table typed or pasted into the editor (e.g. cells copied from Excel)."""

    type_id = "data.table"
    label = "Table"
    category = "Data / Import"
    description = (
        "A small table inside the graph. Copy cells in Excel and press Ctrl+V on "
        "the canvas (or on this node) to fill it. The first row is the header."
    )
    inputs = [
        Port("rows", PortType.ANY, access=Access.LIST, default=[], widget="table"),
        Port("infer_types", PortType.BOOLEAN, default=True, optional=True),
    ]
    outputs = [Port("rows", PortType.ANY), Port("columns", PortType.STRING)]

    def run(self, rows: Any, infer_types: bool) -> dict[str, Any]:
        cleaned = [
            {str(k): (tables.infer_value(v) if infer_types else v) for k, v in row.items()}
            for row in _as_list(rows)
            if isinstance(row, dict)
        ]
        return {"rows": cleaned, "columns": tables.columns_of(cleaned)}


@register_node
class TableColumn(Node):
    type_id = "data.column"
    label = "Table Column"
    category = "Data / Table"
    description = "All values of one column (missing cells give None)."
    inputs = [
        Port("rows", PortType.ANY, access=Access.LIST),
        Port("column", PortType.STRING),
    ]
    outputs = [Port("values", PortType.ANY)]

    def run(self, rows: Any, column: str) -> dict[str, Any]:
        return {
            "values": [row.get(column) if isinstance(row, dict) else None for row in _as_list(rows)]
        }


@register_node
class ElementsToTable(Node):
    type_id = "data.elements_to_table"
    label = "Elements to Table"
    category = "Data / Table"
    description = (
        "One row per element with GlobalId, class and name, plus the given "
        "attributes or properties ('Pset_WallCommon.FireRating')."
    )
    inputs = [
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port(
            "fields",
            PortType.STRING,
            access=Access.LIST,
            optional=True,
            description='e.g. ["Pset_WallCommon.IsExternal", "Description"]',
        ),
    ]
    outputs = [Port("rows", PortType.ANY)]

    def run(self, elements: Any, fields: Any) -> dict[str, Any]:
        keys = [str(k) for k in _as_list(fields)]
        rows = []
        for element in _as_list(elements):
            row = {
                "GlobalId": getattr(element, "GlobalId", None),
                "IfcClass": element.is_a(),
                "Name": getattr(element, "Name", None),
            }
            row.update({key: element_value(element, key) for key in keys})
            rows.append(row)
        return {"rows": rows}


@register_node
class MatchTable(Node):
    """The bridge between Excel/CSV data and the IFC model."""

    type_id = "data.match_table"
    label = "Match Table to Elements"
    category = "Data / Table"
    description = (
        "Finds the table row for each element by comparing a column with an "
        "attribute or property of the element (default: GlobalId)."
    )
    inputs = [
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port("rows", PortType.ANY, access=Access.LIST),
        Port("column", PortType.STRING, default="GlobalId", description="Key column in the table"),
        Port(
            "element_key",
            PortType.STRING,
            default="GlobalId",
            description="Attribute ('Name') or property ('Pset_X.Mark') of the element",
        ),
    ]
    outputs = [
        Port("matched", PortType.ANY, description="One row per element (None if not found)"),
        Port("found", PortType.BOOLEAN),
        Port("unmatched_rows", PortType.ANY, description="Rows without element (data check)"),
    ]

    def run(self, elements: Any, rows: Any, column: str, element_key: str) -> dict[str, Any]:
        index: dict[str, dict[str, Any]] = {}
        duplicates = []
        for row in _as_list(rows):
            key = (
                str(row.get(column))
                if isinstance(row, dict) and row.get(column) is not None
                else None
            )
            if key is None:
                continue
            if key in index:
                duplicates.append(key)
            index.setdefault(key, row)  # the first row wins
        if duplicates:
            raise ValueError(f"Duplicate keys in column '{column}': {sorted(set(duplicates))[:5]}")

        matched, found, used = [], [], set()
        for element in _as_list(elements):
            value = element_value(element, element_key)
            row = index.get(str(value)) if value is not None else None
            matched.append(row)
            found.append(row is not None)
            if row is not None:
                used.add(str(value))
        unmatched = [row for key, row in index.items() if key not in used]
        return {"matched": matched, "found": found, "unmatched_rows": unmatched}


# --- Rules (no code) ---------------------------------------------------------------

# Accepted column names (lower case) for the rules table, in DE / EN / FR.
RULE_COLUMNS = {
    "query": ("query", "abfrage", "selector", "requête", "requete", "wenn", "if"),
    "class": ("class", "ifcclass", "ifc class", "klasse", "ifc-klasse", "classe"),
    "pset": ("pset", "property set", "propertyset"),
    "property": ("property", "eigenschaft", "propriété", "propriete"),
    "value": ("value", "wert", "valeur", "dann", "then"),
}


def _rule_field(row: dict[str, Any], field: str) -> Any:
    for key, value in row.items():
        if str(key).strip().lower() in RULE_COLUMNS[field]:
            return value
    return None


@register_node
class ApplyRules(Node):
    """Write properties by rules from a table: IF elements match THEN set Pset.Property."""

    type_id = "data.apply_rules"
    label = "Apply Rules"
    category = "IFC / Properties"
    description = (
        "Each row is a rule: Query (or Class) | Pset | Property | Value. Example: "
        "'IfcWall, Pset_WallCommon.IsExternal=TRUE' | Pset_WallCommon | FireRating | EI60. "
        "Missing property sets are created. Rows run from top to bottom."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("rules", PortType.ANY, access=Access.LIST, description="Table with the rules"),
    ]
    outputs = [
        Port("file", PortType.IFC_FILE, passthrough=True),
        Port("report", PortType.ANY, description="What each rule did (as a table)"),
    ]

    def run(self, file: ifcopenshell.file, rules: Any) -> dict[str, Any]:
        from ifcwizard.nodes.ifc import write_property

        report = []
        for number, row in enumerate(_as_list(rules), start=1):
            if not isinstance(row, dict):
                continue
            query = _rule_field(row, "query") or _rule_field(row, "class")
            pset, prop = _rule_field(row, "pset"), _rule_field(row, "property")
            value = tables.infer_value(_rule_field(row, "value"))
            entry = {"Rule": number, "Query": query, "Pset": pset, "Property": prop}
            if not (query and pset and prop):
                report.append(
                    {**entry, "Elements": 0, "Status": "skipped: Query/Pset/Property missing"}
                )
                continue
            try:
                elements = ifcopenshell.util.selector.filter_elements(file, str(query))
            except Exception as exc:  # a typo in one rule must not stop the others
                report.append({**entry, "Elements": 0, "Status": f"invalid query: {exc}"})
                continue
            for element in sorted(elements, key=lambda e: e.id()):
                write_property(file, element, str(pset), str(prop), value)
            report.append({**entry, "Elements": len(elements), "Status": "ok"})
        return {"file": file, "report": report}


# --- Export -------------------------------------------------------------------------


@register_node
class WriteTable(Node):
    type_id = "data.write_table"
    label = "Write Table"
    category = "Data / Export"
    description = "Exports rows as CSV, Excel (.xlsx) or JSON, chosen by the file extension."
    has_side_effects = True
    inputs = [
        Port("rows", PortType.ANY, access=Access.LIST),
        Port("path", PortType.STRING, default="export.xlsx", widget="output_file"),
    ]
    outputs = [Port("path", PortType.STRING)]

    def run(self, rows: Any, path: str) -> dict[str, Any]:
        data = [r for r in _as_list(rows) if isinstance(r, dict)]
        return {"path": tables.write_table(data, resolve(path)).name}


@register_node
class WriteJson(Node):
    type_id = "data.write_json"
    label = "Write JSON"
    category = "Data / Export"
    description = "Exports any data as JSON (IFC elements are written as their GlobalId)."
    has_side_effects = True
    inputs = [
        Port("data", PortType.ANY, access=Access.LIST),
        Port("path", PortType.STRING, default="export.json", widget="output_file"),
    ]
    outputs = [Port("path", PortType.STRING)]

    def run(self, data: Any, path: str) -> dict[str, Any]:
        target = resolve(path)

        def default(value: Any) -> Any:
            return getattr(value, "GlobalId", None) or str(value)

        target.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=default) + "\n")
        return {"path": target.name}


# --- Documents ------------------------------------------------------------------------


@register_node
class LinkDocument(Node):
    """Connects a document (PDF, drawing, datasheet, ...) to elements."""

    type_id = "data.link_document"
    label = "Link Document"
    category = "Data / Documents"
    description = (
        "Adds a document reference (IfcDocumentInformation + IfcDocumentReference) "
        "and assigns it to the elements. The file itself is not embedded in the IFC."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
        Port(
            "location",
            PortType.STRING,
            description="File name or URL of the document",
            widget="file",
        ),
        Port("name", PortType.STRING, optional=True),
        Port("identification", PortType.STRING, optional=True, description="Document number"),
    ]
    outputs = [
        Port("reference", PortType.ELEMENT),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        elements: Any,
        location: str,
        name: str | None,
        identification: str | None,
    ) -> dict[str, Any]:
        if not file.by_type("IfcProject"):
            raise ValueError(
                "The model has no IfcProject. Documents are registered on the project; "
                "create one first (e.g. node 'Create Entity' with ifc_class IfcProject)."
            )
        name = name or location
        is_ifc2x3 = file.schema == "IFC2X3"
        # Attribute names differ between schemas; we follow the file's own schema.
        info = ifcopenshell.api.document.add_information(file)
        info_attrs: dict[str, Any] = {"Name": name}
        if identification:
            info_attrs["DocumentId" if is_ifc2x3 else "Identification"] = identification
        if not is_ifc2x3:
            info_attrs["Location"] = location
        ifcopenshell.api.document.edit_information(file, information=info, attributes=info_attrs)

        reference = ifcopenshell.api.document.add_reference(file, information=info)
        # Schema rule (all versions): a reference that points to a document
        # information must not have its own Name; the name is on the information.
        ref_attrs: dict[str, Any] = {"Location": location}
        if identification:
            ref_attrs["ItemReference" if is_ifc2x3 else "Identification"] = identification
        ifcopenshell.api.document.edit_reference(file, reference=reference, attributes=ref_attrs)

        products = _as_list(elements)
        if products:
            ifcopenshell.api.document.assign_document(file, products=products, document=reference)
        return {"reference": reference, "file": file}
