# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Split into Layers: one part per material layer."""

from __future__ import annotations

from pathlib import Path

import ifcopenshell
import ifcopenshell.api.material
import ifcopenshell.util.element
import ifcopenshell.util.representation
import pytest

from ifcwizard.mesh import element_mesh
from ifcwizard.nodes.layers import LAYER_PSET, SplitIntoLayers

SAMPLE = Path(__file__).parent.parent / "examples" / "sample_model.ifc"


@pytest.fixture
def model():
    return ifcopenshell.open(str(SAMPLE))


def by_name(model, name):
    return next(e for e in model.by_type("IfcProduct") if e.Name == name)


def layer_set(model, name, layers):
    """A layer set with (material, thickness in mm) layers; the sample is in mm."""
    api = ifcopenshell.api.material
    result = api.add_material_set(model, name=name, set_type="IfcMaterialLayerSet")
    for material, thickness in layers:
        layer = api.add_layer(model, layer_set=result, material=api.add_material(model, material))
        api.edit_layer(model, layer=layer, attributes={"LayerThickness": thickness})
    return result


def use_layers(model, element, layers, **usage):
    material = layer_set(model, f"{element.Name} set", layers)
    ifcopenshell.api.material.assign_material(
        model, products=[element], type="IfcMaterialLayerSetUsage", material=material
    )
    found = ifcopenshell.util.element.get_material(element, should_skip_usage=False)
    for key, value in usage.items():
        setattr(found, key, value)


def test_wall_is_split_across_its_thickness(model):
    wall = by_name(model, "Wall West")  # 6 m long, 3 m high, 0.3 m thick
    use_layers(model, wall, [("Putz", 20), ("Beton", 200), ("Daemmung", 80)])
    result = SplitIntoLayers("s").run(model, [wall])
    assert [r["Material"] for r in result["table"]] == ["Putz", "Beton", "Daemmung"]
    assert [r["Volume"] for r in result["table"]] == pytest.approx([0.36, 3.6, 1.44])
    parts = result["parts"]
    assert [p.Name for p in parts] == [
        "Wall West - Putz",
        "Wall West - Beton",
        "Wall West - Daemmung",
    ]
    assert all(p.is_a("IfcBuildingElementPart") for p in parts)
    assert {p.id() for p in ifcopenshell.util.element.get_parts(wall)} == {p.id() for p in parts}
    assert [ifcopenshell.util.element.get_material(p).Name for p in parts] == [
        "Putz",
        "Beton",
        "Daemmung",
    ]
    assert ifcopenshell.util.element.get_pset(parts[1], LAYER_PSET, "Thickness") == 200
    # The parts sit where the wall was: together exactly the wall's volume and extent.
    meshes = [element_mesh(p) for p in parts]
    assert sum(m.volume for m in meshes) == pytest.approx(5.4)
    assert min(m.minimum[0] for m in meshes) == pytest.approx(0.0)  # wall runs along Y at x 0..0.3
    assert max(m.maximum[0] for m in meshes) == pytest.approx(0.3)
    # The wall keeps its data but no longer has its own body shape.
    assert ifcopenshell.util.representation.get_representation(wall, "Model", "Body") is None
    assert ifcopenshell.util.element.get_pset(wall, "Pset_WallCommon", "IsExternal") is True


def test_keep_shape_and_slab_layers_downwards(model):
    slab = by_name(model, "Slab EG")  # 0.25 m thick, 60 m²
    use_layers(
        model,
        slab,
        [("Belag", 50), ("Beton", 200)],
        LayerSetDirection="AXIS3",
        DirectionSense="NEGATIVE",
        OffsetFromReferenceLine=250.0,
    )
    result = SplitIntoLayers("s").run(model, [slab], keep_shape=True)
    assert [r["Volume"] for r in result["table"]] == pytest.approx([3.0, 12.0])
    top, bottom = (element_mesh(p) for p in result["parts"])
    assert (top.minimum[2], top.maximum[2]) == pytest.approx((-0.05, 0.0))  # first layer on top
    assert (bottom.minimum[2], bottom.maximum[2]) == pytest.approx((-0.25, -0.05))
    assert ifcopenshell.util.representation.get_representation(slab, "Model", "Body") is not None


def test_all_layered_elements_by_default_others_untouched(model):
    use_layers(model, by_name(model, "Wall South"), [("Beton", 300)])
    use_layers(model, by_name(model, "Wall North"), [("Beton", 150), ("Holz", 150)])
    result = SplitIntoLayers("s").run(model)
    assert {r["Element"] for r in result["table"]} == {"Wall South", "Wall North"}
    assert len(result["parts"]) == 3
    assert result["skipped"] == []
    explicit = SplitIntoLayers("s").run(model, [by_name(model, "Wall East")])
    assert explicit["skipped"] == [by_name(model, "Wall East")] and explicit["parts"] == []
