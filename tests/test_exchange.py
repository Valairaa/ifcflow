# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Table to Model and Update Excel: data in both directions."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import ifcopenshell.util.element
import openpyxl
import pytest

from ifcwizard import tables
from ifcwizard.core.registry import registry
from ifcwizard.nodes import load_builtin_nodes

load_builtin_nodes(include_generated=False, include_plugins=False)
_spec = importlib.util.spec_from_file_location(
    "sample", Path(__file__).parent.parent / "tools" / "make_sample_model.py"
)
sample = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sample)


def run(type_id, **inputs):
    cls = registry.get(type_id)
    values = {p.name: inputs.get(p.name, p.default) for p in cls.inputs}
    return cls("n").run(**values)


@pytest.mark.parametrize("schema", ["IFC2X3", "IFC4", "IFC4X3"])
def test_table_to_model_by_global_id(schema):
    model = sample.build(schema)
    east = next(w for w in model.by_type("IfcWall") if w.Name == "Wall East")
    rows = [
        {"GlobalId": east.GlobalId, "Cost": 1200, "Pset_WallCommon.FireRating": "EI60", "Note": ""},
        {"GlobalId": "nope", "Cost": 5},
    ]
    out = run("data.table_to_model", file=model, rows=rows)
    assert out["elements"] == [east]
    assert ifcopenshell.util.element.get_pset(east, "IFC Wizard", "Cost") == 1200
    assert ifcopenshell.util.element.get_pset(east, "Pset_WallCommon", "FireRating") == "EI60"
    assert [r["Found"] for r in out["report"]] == [True, False]
    assert out["unmatched_rows"] == [rows[1]]


def test_table_to_model_by_name_and_only_some_columns():
    model = sample.build("IFC4")
    rows = [{"Bauteil": "wall inside", "Cost": 7, "Ignore": "x"}]
    out = run(
        "data.table_to_model",
        file=model,
        rows=rows,
        column="Bauteil",
        element_key="Name",
        pset="Kosten",
        columns="Cost",
    )
    inside = out["elements"][0]
    assert inside.Name == "Wall Inside"
    assert ifcopenshell.util.element.get_psets(inside)["Kosten"]["Cost"] == 7
    assert "Ignore" not in ifcopenshell.util.element.get_psets(inside)["Kosten"]


def test_missing_key_column_is_explained():
    with pytest.raises(ValueError, match="no column 'GlobalId'"):
        run("data.table_to_model", file=sample.build("IFC4"), rows=[{"Id": 1}])


def test_update_excel_keeps_the_file_and_adds_columns(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["GlobalId", "Name", "Comment"])
    sheet.append(["A1", "Wall A", "keep me"])
    sheet.append(["B2", "Wall B", None])
    for cell in sheet[1]:  # a formatted header, like in a real list
        cell.font = openpyxl.styles.Font(bold=True)
    workbook.create_sheet("Notes")["A1"] = "other sheet"
    workbook.save(tmp_path / "list.xlsx")

    rows = [{"GlobalId": "B2", "Volume": 3.5}, {"GlobalId": "C3", "Volume": 1, "Name": "=cmd"}]
    out = run("data.update_excel", path="list.xlsx", rows=rows)
    assert (out["path"], out["updated"], out["added"]) == ("list_updated.xlsx", 1, 1)
    result = openpyxl.load_workbook(tmp_path / "list_updated.xlsx")
    assert result.sheetnames == ["Sheet", "Notes"]
    data = tables.read_table(tmp_path / "list_updated.xlsx")
    assert data[0] == {"GlobalId": "A1", "Name": "Wall A", "Comment": "keep me", "Volume": None}
    assert data[1]["Volume"] == 3.5 and data[2]["GlobalId"] == "C3"
    assert result.active["D1"].font.bold  # new column formatted like the header
    assert result.active.cell(4, 2).data_type == "s"  # "=cmd" stays text


def test_update_csv(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    (tmp_path / "list.csv").write_text("GlobalId;Name\nA1;Wall A\n", encoding="utf-8")
    out = run(
        "data.update_excel", path="list.csv", rows=[{"GlobalId": "A1", "Cost": 9}], output="out.csv"
    )
    assert out["updated"] == 1
    assert tables.read_table(tmp_path / "out.csv") == [
        {"GlobalId": "A1", "Name": "Wall A", "Cost": 9}
    ]
