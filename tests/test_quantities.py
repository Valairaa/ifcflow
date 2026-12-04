# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Calculate Quantities and Set Psets."""

from __future__ import annotations

from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element
import pytest

from ifcwizard.nodes.elements import DeconstructElement
from ifcwizard.nodes.ifc import SetPsets
from ifcwizard.nodes.quantities import CalculateQuantities

SAMPLE = Path(__file__).parent.parent / "examples" / "sample_model.ifc"


@pytest.fixture
def model():
    return ifcopenshell.open(str(SAMPLE))


def by_name(model, name):
    return next(e for e in model.by_type("IfcProduct") if e.Name == name)


def test_wall_quantities_in_its_own_axes(model):
    q = CalculateQuantities("q").run(by_name(model, "Wall West"))
    assert (q["length"], q["width"], q["height"]) == pytest.approx((6, 0.3, 3))
    assert q["volume"] == pytest.approx(5.4)
    assert q["footprint"] == pytest.approx(1.8) and q["side_area"] == pytest.approx(18)
    assert "Qto_WallBaseQuantities" in q["quantities"]


def test_quantities_written_as_qto(model):
    walls = model.by_type("IfcWall")
    sets = [CalculateQuantities("q").run(w)["quantities"] for w in walls]
    SetPsets("s").run(model, walls, sets)
    qto = ifcopenshell.util.element.get_pset(walls[0], "Qto_WallBaseQuantities")
    assert qto["GrossVolume"] == pytest.approx(CalculateQuantities("q").run(walls[0])["volume"])
    assert model.by_id(qto["id"]).is_a("IfcElementQuantity")


def test_copy_psets_from_one_element_to_others(model):
    source = by_name(model, "Wall South")
    targets = model.by_type("IfcPipeSegment")
    SetPsets("s").run(model, targets, DeconstructElement("d").run(source)["psets"])
    assert all(
        ifcopenshell.util.element.get_pset(t, "Pset_WallCommon", "IsExternal") is True
        for t in targets
    )


def test_element_without_shape_gives_clear_error():
    model = ifcopenshell.file(schema="IFC4")
    wall = model.createIfcWall(ifcopenshell.guid.new(), Name="W")
    with pytest.raises(ValueError, match="has no shape"):
        CalculateQuantities("q").run(wall)


def test_base_quantities_for_the_whole_model(model):
    from ifcwizard.nodes.quantities import GenerateBaseQuantities

    result = GenerateBaseQuantities("b").run(model)
    names = {e.Name for e in result["elements"]}
    assert {"Wall South", "Slab EG"} <= names
    wall = by_name(model, "Wall South")
    qto = ifcopenshell.util.element.get_pset(wall, "Qto_WallBaseQuantities")
    # The sample model is in millimetres: values are written in the model's units.
    assert (qto["Length"], qto["Width"], qto["Height"]) == pytest.approx((10000, 300, 3000))
    assert qto["NetVolume"] == pytest.approx(9.0)
    slab = ifcopenshell.util.element.get_pset(by_name(model, "Slab EG"), "Qto_SlabBaseQuantities")
    assert slab["GrossArea"] == pytest.approx(60.0)


def test_base_quantities_table_lists_the_quantities_with_units(model):
    """The table for Excel carries the quantities, not only the elements."""
    from ifcwizard.nodes.quantities import GenerateBaseQuantities

    table = GenerateBaseQuantities("b").run(model)["table"]
    row = next(r for r in table if r["Name"] == "Wall South")
    assert row["IfcClass"] == "IfcWall" and row["GlobalId"]
    assert row["Length [mm]"] == pytest.approx(10000)
    assert row["NetVolume [m³]"] == pytest.approx(9.0)
    slab = next(r for r in table if r["Name"] == "Slab EG")
    assert slab["GrossArea [m²]"] == pytest.approx(60.0)


def test_base_quantities_are_listed_when_the_model_has_them_already(model):
    """Models from Archicad or Revit bring Qto sets: the outputs still list every value.

    IfcOpenShell's edit_qto removes the values it updates from the dict it is given.
    """
    from ifcwizard.nodes.quantities import GenerateBaseQuantities

    GenerateBaseQuantities("first").run(model)
    again = GenerateBaseQuantities("again").run(model)
    row = next(r for r in again["table"] if r["Name"] == "Wall South")
    assert row["NetVolume [m³]"] == pytest.approx(9.0)
    wall = again["elements"].index(by_name(model, "Wall South"))
    assert again["quantities"][wall]["Qto_WallBaseQuantities"]["Length"] == pytest.approx(10000)


def test_base_quantities_only_for_given_elements_and_twice_is_safe(model):
    from ifcwizard.nodes.quantities import GenerateBaseQuantities

    wall = by_name(model, "Wall South")
    node = GenerateBaseQuantities("b")
    first = node.run(model, [wall])
    assert first["elements"] == [wall]
    node.run(model, [wall])  # again: updates, no second quantity set
    sets = [
        r.RelatingPropertyDefinition
        for r in wall.IsDefinedBy
        if r.RelatingPropertyDefinition.Name == "Qto_WallBaseQuantities"
    ]
    assert len(sets) == 1
    assert (
        ifcopenshell.util.element.get_pset(by_name(model, "Slab EG"), "Qto_SlabBaseQuantities")
        is None
    )
