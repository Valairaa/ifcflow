# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Excel / CSV / JSON <-> model, in both directions.

Read Table (costs.xlsx) ─> Table to Model (key: GlobalId) ─> Save IFC
    every column of a row becomes a property of the element with that key

Select ─> Elements to Table ─> Update Excel (list.xlsx, key: GlobalId)
    the values are written into YOUR Excel file: matching rows are updated,
    new columns added, formatting and other sheets stay as they are
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Any

import ifcopenshell

from ifcwizard import tables
from ifcwizard.condition import ElementValues
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.nodes.ifc import write_property
from ifcwizard.workspace import resolve


def _rows(value: Any) -> list[dict[str, Any]]:
    items = value if isinstance(value, list) else [value]
    return [r for r in items if isinstance(r, dict)]


def _key(value: Any, exact: bool) -> str | None:
    """Text used to match keys; GlobalIds exactly, everything else ignoring case."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # 12.0 from Excel matches "12"
    text = str(value).strip()
    return text if exact else text.casefold()


def _split_names(text: Any) -> list[str]:
    return [p.strip() for p in re.split(r"[,;\n]", str(text or "")) if p.strip()]


@register_node
class TableToModel(Node):
    type_id = "data.table_to_model"
    label = "Table to Model"
    category = "Data / Table"
    description = (
        "Writes the columns of a table (Excel, CSV, JSON) as properties onto the "
        "elements: each row is matched by its key column (e.g. GlobalId, Name, Tag "
        "or a property). A column 'Pset_X.Prop' goes to that set, the others to "
        "'pset'. Empty cells are skipped. The report shows what was written."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("rows", PortType.ANY, "The table, e.g. from Read Table", access=Access.LIST),
        Port("column", PortType.STRING, "Key column in the table", default="GlobalId"),
        Port(
            "element_key",
            PortType.STRING,
            "What the key is on the element: GlobalId, Name, Tag, a property, ...",
            default="GlobalId",
        ),
        Port("pset", PortType.STRING, "Property set for plain columns", default="IFC Wizard"),
        Port(
            "columns",
            PortType.STRING,
            "Only these columns (comma separated); empty = all",
            optional=True,
        ),
    ]
    outputs = [
        Port("file", PortType.IFC_FILE, passthrough=True),
        Port("elements", PortType.ELEMENT, "Elements that got values"),
        Port("report", PortType.ANY, "One row per table row: found? what was written"),
        Port("unmatched_rows", PortType.ANY, "Rows without an element (data check)"),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        rows: Any,
        column: str,
        element_key: str,
        pset: str,
        columns: str | None = None,
    ) -> dict[str, Any]:
        table = _rows(rows)
        if table and column not in table[0]:
            raise ValueError(f"The table has no column '{column}'. Columns: {list(table[0])}")
        wanted = _split_names(columns) if columns else None
        by_guid = element_key.strip().lower() == "globalid"
        index: dict[str, ifcopenshell.entity_instance] = {}
        if not by_guid:
            for element in file.by_type("IfcProduct"):
                key = _key(ElementValues(element).get(element_key), exact=False)
                if key is not None:
                    index.setdefault(key, element)

        changed: dict[int, ifcopenshell.entity_instance] = {}
        report, unmatched = [], []
        for row in table:
            key = _key(row.get(column), exact=by_guid)
            element = None
            if key is not None and by_guid:
                try:
                    element = file.by_guid(key)
                except RuntimeError:
                    element = None
            elif key is not None:
                element = index.get(key)
            if element is None:
                unmatched.append(row)
                report.append({"Key": row.get(column), "Found": False, "Written": ""})
                continue
            written = []
            for name, value in row.items():
                if name == column or value is None or value == "":
                    continue
                if wanted is not None and name not in wanted:
                    continue
                target, _, prop = name.partition(".") if "." in name else (pset, "", name)
                write_property(file, element, target, prop, value)
                written.append(f"{target}.{prop}")
            changed[element.id()] = element
            report.append({"Key": row.get(column), "Found": True, "Written": ", ".join(written)})
        return {
            "file": file,
            "elements": list(changed.values()),
            "report": report,
            "unmatched_rows": unmatched,
        }


@register_node
class UpdateExcel(Node):
    type_id = "data.update_excel"
    label = "Update Excel"
    category = "Data / Export"
    description = (
        "Writes values into an EXISTING Excel (or CSV) file: rows with the same key "
        "(e.g. GlobalId) are updated, missing columns added, new keys appended. "
        "Formatting, formulas and other sheets stay as they are. Saved as a new file."
    )
    has_side_effects = True
    file_inputs = ("path",)
    inputs = [
        Port("path", PortType.STRING, "Your Excel / CSV file", widget="file", accept=".xlsx,.csv"),
        Port("rows", PortType.ANY, "New values, e.g. from Elements to Table", access=Access.LIST),
        Port("column", PortType.STRING, "Key column (in both)", default="GlobalId"),
        Port(
            "output", PortType.STRING, "Name of the new file", optional=True, widget="output_file"
        ),
        Port("sheet", PortType.STRING, "Excel sheet (default: first)", optional=True),
        Port(
            "add_missing",
            PortType.BOOLEAN,
            "Append rows whose key is not in the file",
            default=True,
        ),
    ]
    outputs = [
        Port("path", PortType.STRING),
        Port("updated", PortType.NUMBER, "Rows that were changed"),
        Port("added", PortType.NUMBER, "Rows that were appended"),
    ]

    def run(
        self,
        path: str,
        rows: Any,
        column: str,
        output: str | None = None,
        sheet: str | None = None,
        add_missing: bool = True,
    ) -> dict[str, Any]:
        source = resolve(path)
        if not source.exists():
            raise FileNotFoundError(f"'{path}' is not in the workspace: upload it first")
        target = (
            resolve(output) if output else source.with_name(f"{source.stem}_updated{source.suffix}")
        )
        if source.suffix.lower() in (".xlsx", ".xlsm"):
            updated, added = _update_xlsx(source, target, _rows(rows), column, sheet, add_missing)
        elif source.suffix.lower() == ".csv":
            updated, added = _update_csv(source, target, _rows(rows), column, add_missing)
        else:
            raise ValueError("Update Excel works with .xlsx and .csv files")
        return {"path": target.name, "updated": updated, "added": added}


def _update_xlsx(
    source: Path,
    target: Path,
    rows: list[dict[str, Any]],
    column: str,
    sheet: str | None,
    add_missing: bool,
) -> tuple[int, int]:
    from copy import copy

    import openpyxl

    workbook = openpyxl.load_workbook(source)  # keeps formatting, formulas, other sheets
    worksheet = workbook[sheet] if sheet else workbook.worksheets[0]
    header = {
        str(cell.value).strip(): cell.column
        for cell in worksheet[1]
        if cell.value is not None and str(cell.value).strip()
    }
    if column not in header:
        raise ValueError(f"The file has no column '{column}'. Columns: {list(header)}")
    exact = column.lower() == "globalid"
    positions = {}
    for r in range(2, worksheet.max_row + 1):
        key = _key(worksheet.cell(r, header[column]).value, exact)
        if key is not None:
            positions.setdefault(key, r)

    last_header = worksheet.cell(1, max(header.values()))
    updated = added = 0
    for row in rows:
        key = _key(row.get(column), exact)
        if key is None:
            continue
        number = positions.get(key)
        if number is None:
            if not add_missing:
                continue
            number = worksheet.max_row + 1
            positions[key] = number
            worksheet.cell(number, header[column], tables._cell(row.get(column)))
            added += 1
        else:
            updated += 1
        for name, value in row.items():
            if name == column:
                continue
            if name not in header:  # a new column, formatted like the last header
                index = max(header.values()) + 1
                cell = worksheet.cell(1, index, name)
                cell.font, cell.fill = copy(last_header.font), copy(last_header.fill)
                cell.alignment, cell.border = copy(last_header.alignment), copy(last_header.border)
                header[name] = index
            cell = worksheet.cell(number, header[name], tables._cell(value))
            if tables._is_formula_like(cell.value):
                cell.data_type = "s"  # never let text become a formula
    workbook.save(target)
    return updated, added


def _update_csv(
    source: Path, target: Path, rows: list[dict[str, Any]], column: str, add_missing: bool
) -> tuple[int, int]:
    text = source.read_text(encoding="utf-8-sig")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = list(csv.DictReader(io.StringIO(text), dialect=dialect))
    columns = list(reader[0].keys()) if reader else [column]
    if column not in columns:
        raise ValueError(f"The file has no column '{column}'. Columns: {columns}")
    exact = column.lower() == "globalid"
    positions = {_key(r[column], exact): i for i, r in enumerate(reader)}
    updated = added = 0
    for row in rows:
        key = _key(row.get(column), exact)
        if key is None:
            continue
        if key in positions:
            existing = reader[positions[key]]
            updated += 1
        elif add_missing:
            existing = {column: tables._cell(row.get(column))}
            reader.append(existing)
            positions[key] = len(reader) - 1
            added += 1
        else:
            continue
        for name, value in row.items():
            if name not in columns:
                columns.append(name)
            if name != column:
                existing[name] = tables._csv_safe(tables._cell(value))
    with target.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, delimiter=dialect.delimiter)
        writer.writeheader()
        writer.writerows(reader)
    return updated, added
