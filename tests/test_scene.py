# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""The 3D scene: model buffers, replaced model versions, picking details."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from ifcwizard import web
from ifcwizard.scene import SceneCache, tessellate

ROOT = Path(__file__).parent.parent
_spec = importlib.util.spec_from_file_location("sample", ROOT / "tools" / "make_sample_model.py")
sample = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sample)


@pytest.mark.parametrize("schema", ["IFC2X3", "IFC4", "IFC4X3"])
def test_tessellate_gives_one_buffer_per_model(schema):
    model = sample.build(schema)
    mesh = tessellate(model)
    assert {e["ifc_class"] for e in mesh.elements} >= {"IfcWall", "IfcSlab"}
    assert len(mesh.positions) == len(mesh.normals) == len(mesh.colors)
    assert mesh.indices.max() < len(mesh.positions)
    assert len(mesh.triangle_element) == len(mesh.indices)
    assert mesh.triangle_element.max() < len(mesh.elements)
    # metres: the sample building is 10 m x 6 m
    assert np.ptp(mesh.positions[:, 0]) == pytest.approx(10, abs=0.5)
    buffers = mesh.to_dict()
    assert len(buffers["indices"]) == mesh.indices.size * 4  # uint32 bytes


def test_cache_keeps_an_unchanged_model():
    model = sample.build("IFC4")
    cache = SceneCache()
    assert cache.model(model) is cache.model(model)


def graph(nodes, edges):
    return json.dumps(
        {
            "format_version": 1,
            "nodes": nodes,
            "edges": [
                {"source": s, "source_port": sp, "target": t, "target_port": tp}
                for s, sp, t, tp in edges
            ],
        }
    )


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("IFCWIZARD_WORKSPACE", str(tmp_path))
    sample.build("IFC4").write(str(tmp_path / "sample.ifc"))
    web.init()
    return tmp_path


def test_scene_shows_the_final_model_and_shapes(workspace):
    answer = json.loads(
        web.run(
            graph(
                [
                    {"id": "load", "type": "ifc.load", "values": {"path": "sample.ifc"}},
                    {"id": "unit", "type": "patch.convert_unit", "values": {"unit": "MILLIMETER"}},
                    {"id": "sel", "type": "ifc.select", "values": {"query": "IfcWall"}},
                    {"id": "shape", "type": "geom.from_element", "values": {}},
                ],
                [
                    ("load", "file", "unit", "file"),
                    ("unit", "file", "sel", "file"),
                    ("sel", "elements", "shape", "element"),
                ],
            )
        )
    )
    scene = web.scene()
    # the model before "Convert Length Unit" is replaced: only the new one is shown
    assert len(scene["models"]) == 1
    model = scene["models"][0]
    assert len(scene["previews"]) == 5
    # elements in the results name their model, so the view can highlight them
    first = answer["results"]["sel"]["outputs"]["elements"][0]
    assert first["model"] == model["key"]
    # a model the view already has is not sent again
    again = web.scene([model["version"]])["models"][0]
    assert again["unchanged"] and "positions" not in again

    info = json.loads(web.element_info(model["key"], first["id"]))
    assert info["ifc_class"] == "IfcWall" and info["container"] == "EG"
    assert "Pset_WallCommon" in info["psets"]
    assert "error" in json.loads(web.element_info("nope", 1))


def test_stage_shows_the_model_before_later_edits(workspace):
    """The eye on a node: 3D shows the model as it was right after that node."""
    nodes = [
        {"id": "load", "type": "ifc.load", "values": {"path": "sample.ifc"}},
        {"id": "sel", "type": "ifc.select", "values": {"query": "IfcWall"}},
        {"id": "del", "type": "ifc.remove_elements", "values": {}},
    ]
    edges = [
        ("load", "file", "sel", "file"),
        ("load", "file", "del", "file"),
        ("sel", "elements", "del", "elements"),
    ]
    web.run(graph(nodes, edges))
    final = web.scene()
    assert not any(e["ifc_class"] == "IfcWall" for e in final["models"][0]["elements"])
    assert final["stage"] is None

    web.run(graph(nodes, edges), view_node="sel")
    stage = web.scene()
    assert stage["stage"] == "sel"
    walls = [e for e in stage["models"][0]["elements"] if e["ifc_class"] == "IfcWall"]
    assert len(walls) == 5  # still there at this stage
    assert stage["models"][0]["version"] != final["models"][0]["version"]


@pytest.mark.parametrize("schema", ["IFC2X3", "IFC4", "IFC4X3"])
def test_local_shapes_land_where_world_coordinates_put_them(schema):
    """Speed trick (shared shapes in local coordinates) must not move anything."""
    import ifcopenshell.geom

    model = sample.build(schema)
    mesh = tessellate(model)
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    iterator = ifcopenshell.geom.iterator(settings, model, 1)
    assert iterator.initialize()
    reference = {}
    while True:
        shape = iterator.get()
        verts = np.array(shape.geometry.verts).reshape(-1, 3)
        reference[shape.id] = (verts.min(axis=0), verts.max(axis=0))
        if not iterator.next():
            break
    for index, element in enumerate(mesh.elements):
        corners = mesh.positions[mesh.indices[mesh.triangle_element == index].reshape(-1)]
        low, high = reference[element["id"]]
        assert corners.min(axis=0) == pytest.approx(low, abs=1e-4)
        assert corners.max(axis=0) == pytest.approx(high, abs=1e-4)


# --- The fast 3D view (IFClite in the browser): Python sends IFC text -----------------------


def test_unchanged_geometry_names_the_file(workspace):
    """Property edits don't change the 3D view: the browser is told the loaded file (no rewrite)."""
    nodes = [
        {"id": "load", "type": "ifc.load", "values": {"path": "sample.ifc"}},
        {"id": "sel", "type": "ifc.select", "values": {"query": "IfcWall"}},
        {"id": "set", "type": "ifc.set_property", "values": {"value": True}},
    ]
    edges = [
        ("load", "file", "sel", "file"),
        ("load", "file", "set", "file"),
        ("sel", "elements", "set", "elements"),
    ]
    answer = json.loads(web.run(graph(nodes, edges)))
    assert answer["results"]["set"]["status"] == "ok"
    model = web.scene(sources=True)["models"][0]
    assert model["source_file"] == "sample.ifc" and "source" not in model
    walls = [e for e in model["elements"] if e["ifc_class"] == "IfcWall"]
    assert len(walls) == 5 and all(e["global_id"] for e in walls)
    assert not any(e["ifc_class"] == "IfcSpace" for e in model["elements"])
    assert "positions" not in model  # the browser computes the triangles
    # the exact way is still there, with its own version
    exact = web.scene([model["version"]])["models"][0]
    assert "positions" in exact and exact["version"] != model["version"]


def test_changed_geometry_and_stages_send_new_text(workspace):
    nodes = [
        {"id": "load", "type": "ifc.load", "values": {"path": "sample.ifc"}},
        {"id": "sel", "type": "ifc.select", "values": {"query": "IfcWall"}},
        {"id": "del", "type": "ifc.remove_elements", "values": {}},
    ]
    edges = [
        ("load", "file", "sel", "file"),
        ("load", "file", "del", "file"),
        ("sel", "elements", "del", "elements"),
    ]
    web.run(graph(nodes, edges))
    final = web.scene(sources=True)["models"][0]
    assert final["source"].count(b"IFCWALL(") == 0  # written anew: the walls are gone

    web.run(graph(nodes, edges), view_node="sel")  # the stage before the walls were removed
    stage = web.scene(sources=True)["models"][0]
    assert stage["source_file"] == "sample.ifc"  # nothing changed yet at that stage
    assert stage["version"].startswith("stage-sel:")


def test_models_in_national_coordinates_keep_millimetres(workspace):
    """LV95: x = 2 600 000 m. The 3D view gets coordinates minus an origin near the model."""
    import ifcopenshell

    model = sample.build("IFC4")  # millimetres, all placements relative to the world
    for placement in model.by_type("IfcLocalPlacement"):
        point = placement.RelativePlacement.Location
        x, y, z = point.Coordinates
        point.Coordinates = (x + 2_600_000_250.0, y + 1_200_000_500.0, z)
    model.write(str(workspace / "lv95.ifc"))
    web.run(graph([{"id": "load", "type": "ifc.load", "values": {"path": "lv95.ifc"}}], []))

    scene = web.scene()
    x0, y0, z0 = scene["origin"]
    assert abs(x0 - 2_600_000) < 100 and abs(y0 - 1_200_000) < 100 and z0 == 0
    positions = np.frombuffer(scene["models"][0]["positions"], dtype=np.float32).reshape(-1, 3)
    assert np.abs(positions).max() < 1000  # small numbers: float32 keeps ~0.1 mm
    assert np.ptp(positions[:, 0]) == pytest.approx(10, abs=0.5)
    # the same corner as without the shift, to the millimetre
    reference = tessellate(ifcopenshell.open(str(workspace / "lv95.ifc")), origin=(x0, y0, z0))
    assert positions.min(axis=0) == pytest.approx(reference.positions.min(axis=0), abs=1e-3)
    assert web.scene(sources=True)["origin"] == scene["origin"]


def test_the_origin_the_browser_already_shows_is_kept(workspace):
    """The model shown before Python opened it must not jump when Python's scene arrives."""
    web.run(graph([{"id": "load", "type": "ifc.load", "values": {"path": "sample.ifc"}}], []))
    plain = web.scene(sources=True)
    kept = web.scene(sources=True, file_origins={"sample.ifc": [100, 200, 0]})
    assert plain["origin"] == [0.0, 0.0, 0.0] and kept["origin"] == [100.0, 200.0, 0.0]
    assert kept["models"][0]["version"] != plain["models"][0]["version"]  # rebuilt, not reused
    exact = web.scene(file_origins={"sample.ifc": [100, 200, 0]})
    positions = np.frombuffer(exact["models"][0]["positions"], dtype=np.float32).reshape(-1, 3)
    assert positions[:, 0].max() < -80  # the sample building (x 0 .. 10 m) minus 100 m
