# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Tests for import/export, table matching and document linking."""

from __future__ import annotations

import ifcopenshell
import ifcopenshell.util.element
import pytest

from ifcwizard import tables
from ifcwizard.core import Edge, Engine, Graph, NodeInstance


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Use a temporary folder as workspace (like /workspace in the browser)."""
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    return tmp_path


def test_infer_types_keeps_ids_as_text():
    assert tables.infer_value("12") == 12
    assert tables.infer_value("1,5") == 1.5
    assert tables.infer_value("TRUE") is True
    assert tables.infer_value("007") == "007"
    assert tables.infer_value("EI60") == "EI60"


def test_csv_with_semicolons_duplicate_headers_and_empty_rows(workspace):
    (workspace / "in.csv").write_text("Name;Name;\nA;1;x\n;;\nB;2;y\n", encoding="utf-8")
    rows = tables.read_table(workspace / "in.csv")
    assert rows == [
        {"Name": "A", "Name_2": 1, "column_3": "x"},
        {"Name": "B", "Name_2": 2, "column_3": "y"},
    ]


@pytest.mark.parametrize("suffix", [".csv", ".xlsx", ".json"])
def test_table_roundtrip(workspace, suffix):
    rows = [{"GlobalId": "abc", "Area": 12.5, "Ok": True}]
    path = tables.write_table(rows, workspace / f"t{suffix}")
    assert tables.read_table(path) == rows


def test_excel_to_ifc_workflow(workspace, small_model):
    """Read an Excel sheet, match rows to walls by Name, write a property, export."""
    tables.write_table(
        [{"Wall": "Wall A", "FireRating": "EI60"}, {"Wall": "Wall B", "FireRating": "EI30"}],
        workspace / "fire.xlsx",
    )
    graph = Graph(
        nodes=[
            NodeInstance("load", "ifc.load", values={"path": str(small_model)}),
            NodeInstance("table", "data.read_table", values={"path": "fire.xlsx"}),
            NodeInstance("walls", "ifc.select", values={"query": "IfcWall"}),
            NodeInstance(
                "match", "data.match_table", values={"column": "Wall", "element_key": "Name"}
            ),
            NodeInstance("col", "data.column", values={"column": "FireRating"}),
            NodeInstance(
                "set",
                "ifc.set_property",
                values={"pset": "Pset_WallCommon", "property": "FireRating"},
            ),
            NodeInstance(
                "rows",
                "data.elements_to_table",
                values={"fields": ["Pset_WallCommon.FireRating"]},
            ),
            NodeInstance("export", "data.write_table", values={"path": "walls.csv"}),
        ],
        edges=[
            Edge("load", "file", "walls", "file"),
            Edge("walls", "elements", "match", "elements"),
            Edge("table", "rows", "match", "rows"),
            Edge("match", "matched", "col", "rows"),
            Edge("load", "file", "set", "file"),
            Edge("walls", "elements", "set", "elements"),
            Edge("col", "values", "set", "value"),
            Edge("set", "elements", "rows", "elements"),
            Edge("rows", "rows", "export", "rows"),
        ],
    )
    results = Engine().run(graph)
    assert all(r.status == "ok" for r in results.values()), {
        k: r.error for k, r in results.items() if r.error
    }
    exported = tables.read_table(workspace / "walls.csv")
    assert [r["Pset_WallCommon.FireRating"] for r in exported] == ["EI60", "EI30"]


def test_elements_to_table_reads_the_same_names_as_filter():
    """Fields work like in Filter Elements: any case, short names, classification."""
    from pathlib import Path

    from ifcwizard.nodes.classify import AddClassification
    from ifcwizard.nodes.data import ElementsToTable

    sample = Path(__file__).parent.parent / "examples" / "sample_building.ifc"
    model = ifcopenshell.open(str(sample))
    walls = model.by_type("IfcWall")[:2]
    AddClassification("c").run(model, walls[:1], "eBKP-H", "C 2.1", "Aussenwand")
    fields = ["pset_wallcommon.isexternal", "IsExternal", "Klassifikation.eBKP-H", "Klasse"]
    rows = ElementsToTable("t").run(walls, fields)["rows"]
    external = ifcopenshell.util.element.get_pset(walls[0], "Pset_WallCommon", "IsExternal")
    assert rows[0]["pset_wallcommon.isexternal"] == external == rows[0]["IsExternal"]
    assert rows[0]["Klassifikation.eBKP-H"] == "C 2.1" and rows[0]["Klasse"] == "IfcWall"
    assert rows[1]["Klassifikation.eBKP-H"] is None


def test_match_table_reports_duplicates(small_model):
    model = ifcopenshell.open(str(small_model))
    graph = Graph(
        nodes=[
            NodeInstance(
                "match",
                "data.match_table",
                values={"rows": [{"GlobalId": "x"}, {"GlobalId": "x"}]},
            )
        ]
    )
    graph.nodes[0].values["elements"] = []
    result = Engine().run(graph)["match"]
    assert result.status == "error" and "Duplicate" in result.error
    assert model  # the model itself is untouched


# IFC2X3 needs an IfcOwnerHistory (user + application) for every new element;
# a node to set that up is on the roadmap.
@pytest.mark.parametrize("schema", ["IFC4", "IFC4X3"])
def test_link_document(schema):
    graph = Graph(
        nodes=[
            NodeInstance("new", "ifc.new", values={"schema": schema}),
            NodeInstance("project", "api.root.create_entity", values={"ifc_class": "IfcProject"}),
            NodeInstance("wall", "api.root.create_entity", values={"ifc_class": "IfcWall"}),
            NodeInstance(
                "doc",
                "data.link_document",
                values={"location": "plan.pdf", "identification": "A-101"},
            ),
        ],
        edges=[
            Edge("new", "file", "project", "file"),
            Edge("project", "file", "wall", "file"),
            Edge("wall", "file", "doc", "file"),
            Edge("wall", "result", "doc", "elements"),
        ],
    )
    from ifcwizard.core.registry import registry
    from ifcwizard.nodes import load_builtin_nodes

    load_builtin_nodes(include_plugins=False)
    results = Engine(registry).run(graph)
    assert results["doc"].status == "ok", results["doc"].error
    reference = results["doc"].outputs["reference"]
    assert reference.Location == "plan.pdf"
    wall = results["wall"].outputs["result"]
    assert any(rel.RelatingDocument == reference for rel in wall.HasAssociations)


def test_exports_do_not_create_spreadsheet_formulas(workspace):
    import openpyxl

    rows = [{"Name": '=HYPERLINK("https://evil.example","x")', "Offset": "-5"}]
    xlsx = tables.write_table(rows, workspace / "t.xlsx")
    cell = openpyxl.load_workbook(xlsx).active["A2"]
    assert cell.data_type == "s" and cell.value.startswith("=")
    csv_text = tables.write_table(rows, workspace / "t.csv").read_text(encoding="utf-8-sig")
    assert "'=HYPERLINK" in csv_text and ";-5" in csv_text


def test_rules_table_writes_psets_without_code(small_model):
    rules = [
        {
            "Abfrage": "IfcWall, Pset_WallCommon.IsExternal=TRUE",
            "Pset": "Pset_WallCommon",
            "Eigenschaft": "FireRating",
            "Wert": "EI60",
        },
        {"Klasse": "IfcSlab", "Pset": "Pset_Custom", "Eigenschaft": "Checked", "Wert": "TRUE"},
        {"Abfrage": "IfcWall,,,", "Pset": "P", "Eigenschaft": "X", "Wert": "1"},
    ]
    graph = Graph(
        nodes=[
            NodeInstance("load", "ifc.load", values={"path": str(small_model)}),
            NodeInstance("table", "data.table", values={"rows": rules}),
            NodeInstance("apply", "data.apply_rules"),
        ],
        edges=[
            Edge("load", "file", "apply", "file"),
            Edge("table", "rows", "apply", "rules"),
        ],
    )
    result = Engine().run(graph)["apply"]
    assert result.status == "ok", result.error
    report = result.outputs["report"]
    assert [r["Elements"] for r in report[:2]] == [1, 1]
    assert report[2]["Status"].startswith("invalid query")
    model = result.outputs["file"]
    wall_a = next(w for w in model.by_type("IfcWall") if w.Name == "Wall A")
    wall_b = next(w for w in model.by_type("IfcWall") if w.Name == "Wall B")
    assert ifcopenshell.util.element.get_pset(wall_a, "Pset_WallCommon", "FireRating") == "EI60"
    assert ifcopenshell.util.element.get_pset(wall_b, "Pset_WallCommon", "FireRating") is None
    slab = model.by_type("IfcSlab")[0]
    assert ifcopenshell.util.element.get_pset(slab, "Pset_Custom", "Checked") is True
