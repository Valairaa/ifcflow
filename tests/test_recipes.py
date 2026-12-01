# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The wizard's recipes run on the sample building with their default answers."""

from __future__ import annotations

import shutil
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element
import pytest

from ifcwizard.core import Engine, Graph
from ifcwizard.core.registry import registry
from ifcwizard.nodes import load_builtin_nodes
from ifcwizard.recipes import build_graph, load_recipes

ROOT = Path(__file__).parent.parent
RECIPES = {r["id"]: r for r in load_recipes()}
LANGUAGES = ("de", "en", "fr")


@pytest.fixture(scope="module", autouse=True)
def _all_nodes():
    load_builtin_nodes(include_plugins=False)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    shutil.copy(ROOT / "examples" / "sample_building.ifc", tmp_path)
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    return tmp_path


def run(recipe_id: str, **answers):
    graph = build_graph(RECIPES[recipe_id], {"model": "sample_building.ifc", **answers})
    results = Engine(registry).run(Graph.from_dict(graph))
    errors = {k: r.error for k, r in results.items() if r.status != "ok"}
    assert not errors, errors
    return results


def test_recipes_are_complete():
    for recipe in RECIPES.values():
        for key in ("title", "text"):
            assert set(recipe[key]) == set(LANGUAGES), (recipe["id"], key)
        assert recipe["keywords"]
        ids = [q["id"] for q in recipe["questions"]]
        assert ids[0] == "model" and len(ids) == len(set(ids))
        for question in recipe["questions"]:
            assert set(question["label"]) == set(LANGUAGES), (recipe["id"], question["id"])
            if question["kind"] == "choice":
                assert question["default"] in question["options"]
        for node in recipe["graph"]["nodes"]:
            assert node["type"] in registry, (recipe["id"], node["type"])


def test_every_recipe_runs_with_its_defaults(workspace):
    for recipe_id in RECIPES:
        run(recipe_id)


def saved(workspace: Path, name: str) -> ifcopenshell.file:
    return ifcopenshell.open(str(workspace / name))


def test_storey_names(workspace):
    run("storey-names")
    model = saved(workspace, "sample_building_geschosse.ifc")
    storeys = sorted(model.by_type("IfcBuildingStorey"), key=lambda s: s.Elevation)
    assert [s.Name for s in storeys] == ["1.UG", "EG", "1.OG"]


def test_sort_storeys_fixes_the_misplaced_wall(workspace):
    results = run("sort-storeys")
    assert results["sort"].outputs["count"] == 1
    model = saved(workspace, "sample_building_geschosse.ifc")
    wall = next(w for w in model.by_type("IfcWall") if w.Name == "AW OG Süd")
    assert ifcopenshell.util.element.get_container(wall).Name == "OG 1"


def test_proxies_become_columns(workspace):
    run("proxies-to-class")
    model = saved(workspace, "sample_building_klassen.ifc")
    assert sorted(c.Name for c in model.by_type("IfcColumn")) == ["Stütze 1", "Stütze 2"]
    assert model.by_type("IfcBuildingElementProxy") == []


def test_layer_and_zone_models(workspace):
    layers = run("layer-model")["split"].outputs["table"]
    assert {r["Material"] for r in layers} >= {"Beton", "Dämmung", "Parkett"}
    assert (workspace / "sample_building_schichten.xlsx").exists()
    zones = run("zone-model")["zones"].outputs["table"]
    assert [z["Zone"] for z in zones] == ["Wohnung 1", "Wohnung 2"]
    assert all(z["Spaces"] == 2 for z in zones)


def test_base_quantities_and_classification(workspace):
    run("base-quantities")
    model = saved(workspace, "sample_building_mengen.ifc")
    space = next(s for s in model.by_type("IfcSpace") if s.LongName == "Wohnen Wohnung 1")
    qto = ifcopenshell.util.element.get_pset(space, "Qto_SpaceBaseQuantities")
    assert qto["NetFloorArea"] == pytest.approx((4.94 - 0.36) * (8 - 0.72))  # m²
    assert qto["Height"] == pytest.approx(2400)  # model in mm
    assert qto["NetVolume"] == pytest.approx((4.94 - 0.36) * (8 - 0.72) * 2.4)
    report = run("classify-table")["classify"].outputs["report"]
    assert all(r["Status"] == "ok" for r in report)
    assert [r["Elements"] for r in report] == [12, 1, 2, 0]  # no IfcColumn yet: proxies
