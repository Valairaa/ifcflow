# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Split into Layers: one part per material layer."""

from __future__ import annotations

from pathlib import Path

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.guid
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


# --- Layers as constituents with a shape each (IFC4 reference view, e.g. ArchiCAD/Solibri) ---


def box_mesh(x0, y0, z0, x1, y1, z1):
    """Corners and outward quads of a box (metres, as add_mesh_representation wants)."""
    corners = [
        (x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)
    ]  # index = x + 2 * y + 4 * z
    quads = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]]
    return corners, quads


def reference_view_wall(model, wall):
    """Give the wall two layers the reference-view way: plaster 100 mm + concrete 200 mm."""
    body = ifcopenshell.util.representation.get_representation(wall, "Model", "Body", "MODEL_VIEW")
    context = body.ContextOfItems
    plaster, concrete = box_mesh(0, 0, 0, 6, 0.1, 3), box_mesh(0, 0.1, 0, 6, 0.3, 3)  # metres
    mesh = ifcopenshell.api.geometry.add_mesh_representation(
        model, context=context, vertices=[plaster[0], concrete[0]], faces=[plaster[1], concrete[1]]
    )
    for item in mesh.Items:
        item.Closed = True
    ifcopenshell.api.geometry.unassign_representation(model, product=wall, representation=body)
    ifcopenshell.api.geometry.assign_representation(model, product=wall, representation=mesh)
    api = ifcopenshell.api.material
    constituents = api.add_material_set(model, name="Wand 30", set_type="IfcMaterialConstituentSet")
    for name, item in zip(("Putz", "Beton"), mesh.Items, strict=True):
        constituent = api.add_constituent(
            model, constituent_set=constituents, material=api.add_material(model, name)
        )
        constituent.Name = name
        aspect_body = model.createIfcShapeRepresentation(context, "Body", "Tessellation", [item])
        model.createIfcShapeAspect([aspect_body], name, None, "UNKNOWN", wall.Representation)
    api.assign_material(
        model, products=[wall], type="IfcMaterialConstituentSet", material=constituents
    )
    widths = [
        model.createIfcPhysicalComplexQuantity(
            name,
            None,
            [model.createIfcQuantityLength("Width", None, None, width)],
            "layer",
            None,
            None,
        )
        for name, width in (("Putz", 100.0), ("Beton", 200.0))
    ]
    quantities = model.createIfcElementQuantity(
        ifcopenshell.guid.new(), None, "Qto_WallBaseQuantities", None, None, widths
    )
    model.createIfcRelDefinesByProperties(
        ifcopenshell.guid.new(), None, None, None, [wall], quantities
    )


def test_constituent_layers_with_their_own_shapes(model):
    wall = by_name(model, "Wall West")
    reference_view_wall(model, wall)
    result = SplitIntoLayers("s").run(model)  # empty elements: all layered ones
    assert [r["Material"] for r in result["table"]] == ["Putz", "Beton"]
    assert [r["Thickness"] for r in result["table"]] == pytest.approx([0.1, 0.2])
    assert [r["Volume"] for r in result["table"]] == pytest.approx([1.8, 3.6])
    parts = result["parts"]
    assert [ifcopenshell.util.element.get_material(p).Name for p in parts] == ["Putz", "Beton"]
    assert ifcopenshell.util.element.get_aggregate(parts[0]) == wall
    # the parts sit where the wall is (placed relative to it), with the layers' shapes
    assert element_mesh(parts[1]).volume == pytest.approx(3.6, rel=1e-6)
    assert element_mesh(parts[0]).minimum == pytest.approx(element_mesh(parts[1]).minimum, abs=0.31)
    # the wall shows through its parts; the parts use the aspects' shapes
    assert wall.Representation is None  # the body was its only shape
    aspects = {a.Name: a.ShapeRepresentations[0] for a in model.by_type("IfcShapeAspect")}
    assert [p.Representation.Representations[0] for p in parts] == [
        aspects["Putz"],
        aspects["Beton"],
    ]
    reopened = ifcopenshell.file.from_string(model.to_string())
    assert len(reopened.by_type("IfcBuildingElementPart")) == 2
    problems = validation_errors(reopened)
    assert not problems, problems


def validation_errors(model):
    """Schema errors of a model (IfcOpenShell's validator), as text."""

    import ifcopenshell.validate

    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, logger)
    return [s["message"] for s in logger.statements if s.get("level", "ERROR") == "ERROR"][:5]


def test_a_model_without_layers_says_so():
    with pytest.raises(ValueError, match="No element has material layers"):
        SplitIntoLayers("s").run(ifcopenshell.file(schema="IFC4"))
