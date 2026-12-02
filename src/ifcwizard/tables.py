# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Read and write tables (CSV, Excel, JSON).

A "table" in IFC Wizard is a list of rows, each row a dict ``{column: value}``::

    [{"GlobalId": "2O2Fr$t4X7Zf8NOew3FLOH", "FireRating": "EI60"}, ...]

That's easy to export, and the list nodes / list matching work on it directly.

Data quality rules (applied when reading):

* the first row is the header; empty header cells become ``column_<n>``
* duplicate headers get a suffix: ``Name``, ``Name_2``
* completely empty rows are skipped
* with ``infer_types``, text like ``"12"``, ``"3.5"``, ``"TRUE"`` becomes a number or bool
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

Row = dict[str, Any]

SUPPORTED_READ = (".csv", ".tsv", ".txt", ".xlsx", ".xlsm", ".json")
SUPPORTED_WRITE = (".csv", ".xlsx", ".json")


# --- Helpers ------------------------------------------------------------------


def clean_headers(raw: Iterable[Any]) -> list[str]:
    """Make header names unique and non-empty."""
    headers: list[str] = []
    for index, value in enumerate(raw, start=1):
        name = str(value).strip() if value is not None else ""
        name = name or f"column_{index}"
        base, counter = name, 2
        while name in headers:
            name = f"{base}_{counter}"
            counter += 1
        headers.append(name)
    return headers


def infer_value(value: Any) -> Any:
    """Convert text to int / float / bool.

    Assumptions (documented, so nobody is surprised):
    * ``"TRUE"``/``"FALSE"`` (any case) become booleans
    * a single comma is a decimal comma: ``"1,5"`` -> 1.5
    * text with a leading zero (``"007"``) stays text, it is usually an id
    """
    if not isinstance(value, str):
        return value
    text = value.strip()
    if text.upper() in {"TRUE", "FALSE"}:
        return text.upper() == "TRUE"
    if len(text) > 1 and text[0] == "0" and text[1] not in ".,":
        return value
    try:
        return int(text)
    except ValueError:
        pass
    try:
        # Accept a decimal comma as well (common in Swiss/German exports).
        return float(text.replace(",", ".")) if text.count(",") <= 1 else value
    except ValueError:
        return value


def rows_from_matrix(matrix: Iterable[Iterable[Any]], infer_types: bool) -> list[Row]:
    """Turn a list of rows (first = header) into a list of dicts."""
    iterator = iter(matrix)
    try:
        headers = clean_headers(next(iterator))
    except StopIteration:
        return []
    rows: list[Row] = []
    for cells in iterator:
        values = list(cells)
        if all(v is None or str(v).strip() == "" for v in values):
            continue  # skip empty rows
        values += [None] * (len(headers) - len(values))
        row = {
            h: (infer_value(v) if infer_types else v) for h, v in zip(headers, values, strict=False)
        }
        rows.append(row)
    return rows


def columns_of(rows: list[Row]) -> list[str]:
    """All column names in order of first appearance."""
    columns: list[str] = []
    for row in rows:
        columns += [key for key in row if key not in columns]
    return columns


# --- Reading ------------------------------------------------------------------


def read_table(path: Path, sheet: str | None = None, infer_types: bool = True) -> list[Row]:
    """Read a CSV, Excel or JSON file as a list of rows."""
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv", ".txt"):
        text = path.read_text(encoding="utf-8-sig")  # utf-8-sig removes Excel's BOM
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        return rows_from_matrix(csv.reader(io.StringIO(text), dialect), infer_types)
    if suffix in (".xlsx", ".xlsm"):
        try:
            import openpyxl
        except ImportError as exc:
            raise ImportError("Excel needs openpyxl: pip install 'ifcwizard[excel]'") from exc
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            worksheet = workbook[sheet] if sheet else workbook.worksheets[0]
            return rows_from_matrix(worksheet.iter_rows(values_only=True), infer_types)
        finally:
            workbook.close()
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if not (isinstance(data, list) and all(isinstance(r, dict) for r in data)):
            raise ValueError("A JSON table must be a list of objects: [{...}, {...}]")
        return data
    raise ValueError(f"Unsupported table format '{suffix}'. Use one of {', '.join(SUPPORTED_READ)}")


# --- Writing ------------------------------------------------------------------


# Text starting with one of these is run as a FORMULA by Excel / LibreOffice
# ("CSV injection", e.g. =HYPERLINK(...) leaking data). Exports neutralise it.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _is_formula_like(value: Any) -> bool:
    if not isinstance(value, str) or not value.startswith(FORMULA_START):
        return False
    return infer_value(value) == value  # "-5" is a number, not a formula


def _csv_safe(value: Any) -> Any:
    """Prefix formula-like text with ' so spreadsheet programs show it as text."""
    return f"'{value}" if _is_formula_like(value) else value


def _cell(value: Any) -> Any:
    """Values that CSV/Excel can't store (lists, dicts, IFC objects) become text."""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if hasattr(value, "GlobalId"):
        return value.GlobalId
    return json.dumps(value, default=str, ensure_ascii=False)


def write_table(rows: list[Row], path: Path) -> Path:
    """Write rows to CSV, Excel or JSON (chosen by the file extension)."""
    suffix = path.suffix.lower()
    columns = columns_of(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    if suffix == ".csv":
        with path.open("w", newline="", encoding="utf-8-sig") as handle:  # BOM: Excel opens UTF-8
            writer = csv.DictWriter(handle, fieldnames=columns, delimiter=";")
            writer.writeheader()
            writer.writerows({k: _csv_safe(_cell(v)) for k, v in row.items()} for row in rows)
    elif suffix == ".xlsx":
        try:
            import openpyxl
        except ImportError as exc:
            raise ImportError("Excel needs openpyxl: pip install 'ifcwizard[excel]'") from exc
        from openpyxl.cell import WriteOnlyCell

        workbook = openpyxl.Workbook(write_only=True)  # streams rows: fast for big tables
        sheet = workbook.create_sheet("Sheet")
        sheet.append(columns)
        for row in rows:
            values = []
            for column in columns:
                value = _cell(row.get(column))
                if _is_formula_like(value):  # openpyxl would write it as a formula: force text
                    value = WriteOnlyCell(sheet, value=value)
                    value.data_type = "s"
                values.append(value)
            sheet.append(values)
        workbook.save(path)
    elif suffix == ".json":
        cleaned = [{k: _cell(v) for k, v in row.items()} for row in rows]
        path.write_text(json.dumps(cleaned, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        raise ValueError(f"Unsupported export format '{suffix}'. Use {', '.join(SUPPORTED_WRITE)}")
    return path
