# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Every IFC node in IFC2X3, IFC4 and IFC4X3.

Each test runs the nodes like the engine does (list matching included), then
saves the edited model and checks it with IfcOpenShell's validator,
including the EXPRESS "where" rules of the schema. The schema must never
change on the way (no silent conversion).

``test_every_ifc_node_is_covered`` fails when a new IFC node is added but
not used here, so new nodes get tested in all schemas too.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import ifcopenshell
import ifcopenshell.util.element
import ifcopenshell.util.unit
import ifcopenshell.validate
import pytest

from ifcwizard import mesh
from ifcwizard.core.matching import call_matched
from ifcwizard.core.registry import registry
from ifcwizard.core.types import Access, PortType

SCHEMAS = ["IFC2X3", "IFC4", "IFC4X3"]
TOOLS = Path(__file__).parent.parent / "tools"
_spec = importlib.util.spec_from_file_location("make_sample_model", TOOLS / "make_sample_model.py")
sample = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sample)

USED: set[str] = set()  # node types the tests below ran


def run(type_id: str, **inputs: Any) -> dict[str, Any]:
    """Run one node like the engine: defaults, item/list matching, passthrough."""
    USED.add(type_id)
    cls = registry.get(type_id)
    values = {p.name: inputs.get(p.name, p.default) for p in cls.inputs}
    return call_matched(
        cls(type_id).run,
        values,
        [p.name for p in cls.inputs if p.access == Access.ITEM],
        [p.name for p in cls.outputs],
        [p.name for p in cls.outputs if p.passthrough],
    )


def assert_valid(path: Path, schema: str) -> None:
    model = ifcopenshell.open(str(path))
    assert model.schema == schema, "the schema must not change"
    log = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, log, express_rules=True)
    assert log.statements == [], log.statements[:5]


@pytest.fixture(params=SCHEMAS)
def workspace(request, tmp_path, monkeypatch):
    """A workspace with the sample model in the schema of this test run."""
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    sample.build(request.param).write(str(tmp_path / "sample.ifc"))
    return request.param, tmp_path


def test_sample_model_workflow(workspace):
    schema, folder = workspace
    pipe_class = sample.pipe_class(schema)

    # --- load and query -------------------------------------------------------
    loaded = run("ifc.load", path="sample.ifc")
    model = loaded["file"]
    assert loaded["schema"] == schema
    walls = run("ifc.select", file=model, query="IfcWall")["elements"]
    external = run("ifc.select", file=model, query="IfcWall, Pset_WallCommon.IsExternal=TRUE")
    pipes = run("ifc.select", file=model, query=pipe_class)["elements"]
    assert (len(walls), external["count"], len(pipes)) == (5, 4, 3)
    filtered = run("ifc.filter", elements=walls, condition="IsExternal = wahr und Volumen > 8")
    assert sorted(w.Name for w in filtered["kept"]) == ["Wall North", "Wall South"]
    colored = run("view.color_by", elements=walls, property="Pset_WallCommon.IsExternal")
    assert sum(row["count"] for row in colored["legend"]) == 5
    run("view.color", items=filtered["kept"], color="red")
    inside = next(w for w in walls if w.Name == "Wall Inside")
    east = next(w for w in walls if w.Name == "Wall East")
    assert run("ifc.element_info", element=inside)["ifc_class"] == "IfcWall"
    picked = run("ifc.by_global_id", file=model, global_ids=f"{inside.GlobalId}, {east.GlobalId} x")
    assert picked["elements"] == [inside, east] and picked["missing"] == ["x"]
    assert len(run("ifc.global_ids", elements=walls)["global_ids"]) == 5
    assert run("ifc.get_property", element=east, pset="Pset_WallCommon", property="IsExternal")[
        "value"
    ]
    assert "Pset_WallCommon" in run("ifc.get_psets", element=east)["psets"]
    assert run("ifc.get_attribute", element=east, attribute="Name")["value"] == "Wall East"
    run("ifc.set_attribute", file=model, elements=walls, attribute="Description", value="checked")
    assert east.Description == "checked"

    # --- clash check before anything is changed ----------------------------------
    clash = run("check.clash", file=model, group_a=pipes, group_b=walls)
    assert clash["count"] == 2
    assert [row["count"] for row in clash["coloring"].legend] == [2, 2]  # A red, B orange

    # --- deconstruct, geometry, booleans, create, remove -------------------------
    parts = run("ifc.deconstruct", element=east)
    assert parts["container"].Name == "EG"
    assert parts["location"] == pytest.approx([10, 0, 0])
    axes = run("vec.element_axes", element=east)
    assert axes["origin"] == pytest.approx((10, 0, 0))  # metres, also in mm models
    assert axes["z_axis"] == pytest.approx((0, 0, 1))
    shapes = run("geom.from_element", element=external["elements"])["geometry"]
    union = run("geom.boolean", a=shapes, operation="union")
    assert union["volume"] == pytest.approx(27.72)
    box = run("geom.box", length=1, width=1, height=1)["geometry"]
    cutter = run("geom.move", geometry=box, dx=2, dy=2, dz=-0.5)  # through the slab
    slab = run("ifc.select", file=model, query="IfcSlab")["elements"][0]
    slab_shape = run("geom.from_element", element=slab)["geometry"]
    cut = run("geom.boolean", a=slab_shape, b=cutter["geometry"], operation="difference")
    info = run("geom.info", geometry=cut["geometry"])
    assert info["volume"] == pytest.approx(10 * 6 * 0.25 - 1 * 1 * 0.25)

    merged = run(
        "ifc.create_element",
        file=model,
        ifc_class="IfcWall",
        name="External walls",
        geometry=union["geometry"],
        container=parts["container"],
        properties=parts["psets"],
    )["element"]
    assert mesh.element_mesh(merged).volume == pytest.approx(27.72, rel=1e-6)
    removed = run("ifc.remove_elements", file=model, elements=external["elements"])
    assert removed["count"] == 4
    assert run("ifc.select", file=model, query="IfcWall")["count"] == 2

    # --- structure ----------------------------------------------------------------
    storeys = run("ifc.storeys", file=model)
    assert storeys["names"] == ["EG"]
    storey = storeys["storeys"][0]
    assert merged in run("ifc.contents", container=storey)["elements"]
    run("ifc.assign_container", file=model, elements=pipes, container=storey)

    # --- types, materials, classification -----------------------------------------
    wall_type = run("ifc.create_type", file=model, ifc_class="IfcWallType", name="Concrete 30")
    run("ifc.assign_type", file=model, elements=[merged, inside], type=wall_type["type"])
    assert ifcopenshell.util.element.get_type(inside) == wall_type["type"]
    run(
        "ifc.assign_material", file=model, elements=[merged, inside], material=["Concrete", "Brick"]
    )
    assert [m.Name for m in ifcopenshell.util.element.get_materials(inside)] == ["Brick"]
    run("ifc.add_classification", file=model, elements=[merged, inside], code=["C 2.1", "C 2.2"])
    assert run("ifc.get_classification", element=inside)["code"] == "C 2.2"

    # --- quantities and properties ------------------------------------------------
    quantities = run("ifc.quantities", element=inside)
    assert (quantities["length"], quantities["width"], quantities["height"]) == pytest.approx(
        (5.4, 0.15, 3)
    )
    run("ifc.set_psets", file=model, elements=inside, psets=quantities["quantities"])
    qto = ifcopenshell.util.element.get_pset(inside, "Qto_WallBaseQuantities")
    assert qto["GrossVolume"] == pytest.approx(5.4 * 0.15 * 3)
    base = run("ifc.base_quantities", file=model)
    assert inside in base["elements"]
    scale = ifcopenshell.util.unit.calculate_unit_scale(model)
    qto = ifcopenshell.util.element.get_pset(inside, "Qto_WallBaseQuantities")
    assert qto["Length"] * scale == pytest.approx(5.4)  # updated in place, model units
    assert qto["NetSideArea"] == pytest.approx(5.4 * 3)
    run(
        "ifc.set_property",
        file=model,
        elements=pipes,
        pset="Pset_IfcWizard",
        property="Checked",
        value=True,
    )
    rules = [
        {"Query": "IfcWall", "Pset": "Pset_WallCommon", "Property": "FireRating", "Value": "EI30"},
        {"Query": 'IfcWall, Name="Wall Inside"', "Pset": "Pset_WallCommon",
         "Property": "FireRating", "Value": "EI60"},
    ]  # fmt: skip
    run("data.apply_rules", file=model, rules=rules)
    assert ifcopenshell.util.element.get_pset(inside, "Pset_WallCommon", "FireRating") == "EI60"
    table = run("data.elements_to_table", elements=[merged, inside], fields="Name, IfcClass")
    assert [r["Name"] for r in table["rows"]] == ["External walls", "Wall Inside"]
    to_model = run(
        "data.table_to_model",
        file=model,
        rows=[{"Name": "Wall Inside", "Cost": 1200}],
        column="Name",
        element_key="Name",
    )
    assert to_model["elements"] == [inside]
    matched = run(
        "data.match_table", elements=[inside], rows=table["rows"], column="Name", element_key="Name"
    )
    assert matched["matched"][0]["Name"] == "Wall Inside"
    run("data.link_document", file=model, elements=inside, location="plans/EG.pdf", name="Plan")

    # --- layer model ---------------------------------------------------------------
    import ifcopenshell.api.material as material_api

    layers = material_api.add_material_set(model, name="IW 15", set_type="IfcMaterialLayerSet")
    scale = ifcopenshell.util.unit.calculate_unit_scale(model)
    for name, thickness in (("Gips", 0.025), ("Holz", 0.1), ("Gips", 0.025)):
        layer = material_api.add_layer(
            model, layer_set=layers, material=material_api.add_material(model, name=name)
        )
        material_api.edit_layer(
            model, layer=layer, attributes={"LayerThickness": thickness / scale}
        )
    material_api.assign_material(
        model, products=[inside], type="IfcMaterialLayerSetUsage", material=layers
    )
    split = run("ifc.split_layers", file=model, elements=[inside])
    assert [r["Volume"] for r in split["table"]] == pytest.approx(
        [5.4 * 3 * 0.025, 5.4 * 3 * 0.1, 5.4 * 3 * 0.025]
    )

    # --- zone model from spaces ----------------------------------------------------
    for name, x in (("Room 1", 0.3), ("Room 2", 5.3)):
        run(
            "ifc.create_element",
            file=model,
            ifc_class="IfcSpace",
            name=name,
            geometry=mesh.box(x, 0.3, 0, 4.85, 5.4, 3),
            container=storeys["storeys"][0],
            properties={"Pset_SpaceCommon.Reference": "Unit 1"},
        )
    zones = run("ifc.zones_from_spaces", file=model, group_by="Pset_SpaceCommon.Reference")
    assert zones["table"][0]["Spaces"] == 2
    assert len(zones["volumes"]) == (0 if schema == "IFC2X3" else 1)

    # --- storeys, sorting, classes, classification tables ------------------------
    named = run("ifc.name_storeys", file=model, scheme="EG, 1.OG, 1.UG")
    assert named["new_names"] == ["EG"] and named["storeys"][0].LongName == "Erdgeschoss"
    run("ifc.sort_into_storeys", file=model)
    assert all(
        ifcopenshell.util.element.get_container(w) == named["storeys"][0]
        for w in model.by_type("IfcWall")
    )
    report = run(
        "ifc.classify_table",
        file=model,
        rules=[{"Query": "IfcWall", "Code": "C 2.1", "Name": "Wand"}],
        system="eBKP-H",
    )["report"]
    assert report[0]["Status"] == "ok" and report[0]["Elements"] == len(model.by_type("IfcWall"))
    proxies = run(
        "ifc.change_class", file=model, elements=pipes, ifc_class="IfcBuildingElementProxy"
    )["elements"]
    assert all(p.is_a("IfcBuildingElementProxy") for p in proxies)

    # --- save and validate --------------------------------------------------------
    run("ifc.save", file=model, path="edited.ifc")
    assert_valid(folder / "edited.ifc", schema)


@pytest.mark.parametrize("schema", SCHEMAS)
def test_new_model_from_scratch(schema, tmp_path, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    new = run("ifc.new", schema=schema)
    assert new["schema"] == schema
    project = run("ifc.create_project", file=new["file"], storeys="EG, OG1", elevations="0, 3")
    model, (ground, upper) = project["file"], project["storeys"]
    slab = run(
        "ifc.create_element",
        file=model,
        ifc_class="IfcSlab",
        name="Slab OG1",
        geometry=run("geom.box", z=3, length=4, width=3, height=0.2)["geometry"],
        container=upper,
        properties={"Pset_SlabCommon.IsExternal": False},
    )["element"]
    proxy = run("ifc.create_element", file=model, name="Box")["element"]  # no shape, 1st storey
    assert run("ifc.deconstruct", element=slab)["container"] == upper
    assert run("ifc.deconstruct", element=proxy)["container"] == ground
    assert mesh.element_mesh(slab).minimum == pytest.approx([0, 0, 3])
    assert run("ifc.storeys", file=model)["elevations"] == pytest.approx([0, 3])
    run("ifc.save", file=model, path="new.ifc")
    assert_valid(tmp_path / "new.ifc", schema)


EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.mark.parametrize(
    "example", ["merge_walls.json", "ifc_to_excel.json", "clash_pipes_walls.json"]
)
def test_examples_run_in_every_schema(example, workspace):
    """The start-screen examples work with the sample model in each schema."""
    from ifcwizard.core import Engine, Graph

    schema, folder = workspace
    (folder / "sample.ifc").rename(folder / "sample_model.ifc")
    graph = Graph.load(EXAMPLES / example)
    for node in graph.nodes:
        if node.values.get("query") == "IfcPipeSegment":
            node.values["query"] = sample.pipe_class(schema)  # IFC2X3: IfcFlowSegment
    results = Engine(registry).run(graph)
    assert all(r.status == "ok" for r in results.values()), {
        k: r.error for k, r in results.items() if r.error
    }
    for written in folder.glob("*.ifc"):
        if written.name != "sample_model.ifc":
            assert_valid(written, schema)


@pytest.mark.parametrize("schema", SCHEMAS)
def test_generated_nodes_create_elements_in_every_schema(schema):
    """The generated api.root.create_entity node (used in create_walls.json)."""
    from ifcwizard.nodes.generated import register_generated_nodes

    if "api.root.create_entity" not in registry:
        register_generated_nodes(registry)
    model = run("ifc.new", schema=schema)["file"]
    out = run("api.root.create_entity", file=model, ifc_class="IfcWall", name=["A", "B"])
    assert len(model.by_type("IfcWall")) == 2
    assert all(
        (w.OwnerHistory is not None) == (schema == "IFC2X3") for w in model.by_type("IfcWall")
    )
    assert out is not None


def test_patch_nodes_in_every_schema(workspace):
    """IfcPatch nodes: move/rotate, ids, extract, merge, units, schema."""
    import ifcopenshell.util.placement

    schema, folder = workspace
    model = run("ifc.load", path="sample.ifc")["file"]
    east = next(w for w in model.by_type("IfcWall") if w.Name == "Wall East")
    before = ifcopenshell.util.placement.get_local_placement(east.ObjectPlacement)[:3, 3].copy()

    run("patch.move_rotate", file=model, x=100, y=0, z=0, angle=90)
    after = ifcopenshell.util.placement.get_local_placement(east.ObjectPlacement)[:3, 3]
    scale = ifcopenshell.util.unit.calculate_unit_scale(model)
    # turned 90° anticlockwise first, then moved 100 m in X
    assert after * scale == pytest.approx([100 - before[1] * scale, before[0] * scale, 0], abs=1e-6)

    run("patch.new_global_ids", file=model, only_duplicates=False)

    extracted = run("patch.extract", file=model, query="IfcWall")
    assert extracted["count"] == 5 and extracted["file"].schema == schema
    other = run("ifc.load", path="sample.ifc")["file"]
    run("patch.new_global_ids", file=other, only_duplicates=False)
    merged = run("patch.merge", file=extracted["file"], others=[other])["file"]
    assert len(merged.by_type("IfcWall")) == 10

    mm = run("patch.convert_unit", file=merged, unit="MILLIMETER")["file"]
    assert ifcopenshell.util.unit.calculate_unit_scale(mm) == pytest.approx(0.001)
    run("ifc.save", file=mm, path="patched.ifc")
    assert_valid(folder / "patched.ifc", schema)

    target = "IFC4" if schema != "IFC4" else "IFC4X3"
    converted = run("patch.change_schema", file=other, schema=target)
    assert converted["schema"] == target  # only when asked for explicitly


def test_patch_recipe_nodes():
    """Every usable IfcPatch recipe also exists as an advanced node."""
    from ifcwizard.nodes.patch import register_patch_recipes

    register_patch_recipes(registry)
    node = registry.get("patch.recipe.OffsetObjectPlacements")
    assert [p.name for p in node.inputs][:4] == ["file", "x", "y", "z"]
    model = run("ifc.new", schema="IFC4")["file"]
    assert run("patch.recipe.OffsetObjectPlacements", file=model, x=1)["file"] is model


def test_every_ifc_node_is_covered():
    """New IFC nodes must be added to the tests above (they then run in all schemas)."""
    if not USED:
        pytest.skip("run the whole file to check coverage")
    ifc_nodes = {
        spec["type_id"]
        for spec in registry.specs()
        if not spec["category"].startswith("IfcOpenShell")  # generated nodes
        and spec["type_id"] != "script.python"
        and (
            spec["type_id"].startswith(("ifc.", "geom.", "check."))
            or any(p["type"] in (PortType.IFC_FILE, PortType.ELEMENT) for p in spec["inputs"])
        )
    }
    assert ifc_nodes - USED == set()
