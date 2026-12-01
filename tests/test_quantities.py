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
