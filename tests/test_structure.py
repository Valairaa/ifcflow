# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Attributes and spatial structure nodes."""

from __future__ import annotations

import ifcopenshell
import pytest

from ifcwizard import mesh
from ifcwizard.nodes.elements import CreateElement, DeconstructElement
from ifcwizard.nodes.structure import (
    AssignContainer,
    CreateProject,
    ElementsInContainer,
    GetAttribute,
    SetAttribute,
    Storeys,
)


@pytest.fixture
def project():
    model = ifcopenshell.file(schema="IFC4")
    out = CreateProject("p").run(model, "P", "S", "B", "EG, OG1, OG2", "0; 3.2")
    return model, out["storeys"]


def test_create_project_with_storeys_and_elevations(project):
    model, storeys = project
    info = Storeys("s").run(model)
    assert info["names"] == ["EG", "OG1", "OG2"]
    assert info["elevations"] == pytest.approx([0, 3.2, 6.0])  # 3rd: default 3 m spacing
    assert storeys[1].Elevation == pytest.approx(3200)  # model units are mm
    with pytest.raises(ValueError, match="already has a project"):
        CreateProject("p").run(model, "P", "S", "B", ["EG"], None)


def test_element_in_upper_storey_and_move(project):
    model, storeys = project
    wall = CreateElement("c").run(
        model, "IfcWall", "W", mesh.box(0, 0, 3.2, 1, 1, 1), storeys[1], None
    )["element"]
    assert DeconstructElement("d").run(wall)["container"] == storeys[1]
    assert mesh.element_mesh(wall).minimum == pytest.approx([0, 0, 3.2])  # stays in place
    assert ElementsInContainer("e").run(storeys[1], False)["elements"] == [wall]
    AssignContainer("a").run(model, [wall], storeys[0])
    assert ElementsInContainer("e").run(storeys[0], False)["count"] == 1
    building = model.by_type("IfcBuilding")[0]
    assert wall in ElementsInContainer("e").run(building, True)["elements"]


def test_get_and_set_attribute(project):
    model, storeys = project
    walls = [CreateElement("c").run(model, "IfcWall", n, None, None, None)["element"] for n in "AB"]
    SetAttribute("s").run(model, walls, "Description", ["first", None])
    assert [GetAttribute("g").run(w, "Description")["value"] for w in walls] == ["first", None]
    with pytest.raises(ValueError, match="no attribute"):
        GetAttribute("g").run(walls[0], "Colour")
