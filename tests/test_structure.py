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


# --- Name Storeys / Sort into Storeys -------------------------------------------------


def _storey_model():
    """IFC4, metres-based mm units: storeys at -3, 0, 3, 6 m with odd names, and walls."""
    import ifcopenshell.api.geometry
    import ifcopenshell.api.root
    import ifcopenshell.api.spatial
    import numpy as np

    from ifcwizard.nodes.structure import CreateProject

    model = ifcopenshell.file(schema="IFC4")
    created = CreateProject("p").run(model, "P", "S", "B", "U, A, B, C", "-3, 0, 3, 6")
    walls = {}
    for name, z, storey in (("low", -3, 1), ("ground", 0.02, 1), ("first", 3.1, 1)):
        wall = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall", name=name)
        matrix = np.eye(4)
        matrix[2, 3] = z
        ifcopenshell.api.geometry.edit_object_placement(model, product=wall, matrix=matrix)
        ifcopenshell.api.spatial.assign_container(
            model, products=[wall], relating_structure=created["storeys"][storey]
        )
        walls[name] = wall
    return model, created["storeys"], walls


def test_name_storeys_swiss_scheme_with_ground_floor_at_zero():
    from ifcwizard.nodes.structure import NameStoreys

    model, storeys, _ = _storey_model()
    result = NameStoreys("n").run(model, "EG, 1.OG, 1.UG", 0.0, True)
    assert result["old_names"] == ["U", "A", "B", "C"]
    assert result["new_names"] == ["1.UG", "EG", "1.OG", "2.OG"]
    assert [s.LongName for s in storeys] == [
        "1. Untergeschoss",
        "Erdgeschoss",
        "1. Obergeschoss",
        "2. Obergeschoss",
    ]


@pytest.mark.parametrize(
    ("scheme", "expected"),
    [
        ("EG, OG1, UG1", ["UG1", "EG", "OG1", "OG2"]),
        ("00, 01, -01", ["-01", "00", "01", "02"]),
        ("Level 0, Level 1, Level -1", ["Level -1", "Level 0", "Level 1", "Level 2"]),
    ],
)
def test_name_storeys_other_schemes(scheme, expected):
    from ifcwizard.nodes.structure import NameStoreys

    model, _, _ = _storey_model()
    assert NameStoreys("n").run(model, scheme, 0.0, False)["new_names"] == expected


def test_name_storeys_ground_elsewhere_and_own_names():
    from ifcwizard.nodes.structure import NameStoreys

    model, _, _ = _storey_model()
    # ground floor at +3 m (e.g. a building on a slope)
    assert NameStoreys("n").run(model, "EG, 1.OG, 1.UG", 3.0, False)["new_names"] == [
        "2.UG",
        "1.UG",
        "EG",
        "1.OG",
    ]
    own = NameStoreys("n").run(model, "", 0, False, names="K, E, O1, O2")
    assert own["new_names"] == ["K", "E", "O1", "O2"]
    with pytest.raises(ValueError, match="3 names for 4 storeys"):
        NameStoreys("n").run(model, "", 0, False, names=["a", "b", "c"])


def test_sort_into_storeys_by_placement_height():
    import ifcopenshell.util.element

    from ifcwizard.nodes.structure import SortIntoStoreys

    model, storeys, walls = _storey_model()
    result = SortIntoStoreys("s").run(model, None, "placement", 0.1)
    get = ifcopenshell.util.element.get_container
    assert get(walls["low"]) == storeys[0]
    assert get(walls["ground"]) == storeys[1]  # unchanged: already right
    assert get(walls["first"]) == storeys[2]
    assert {e.Name for e in result["moved"]} == {"low", "first"}
    assert result["count"] == 2
    again = SortIntoStoreys("s").run(model, None, "placement", 0.1)
    assert again["count"] == 0


def test_sort_into_storeys_tolerance_counts_slightly_lower_elements_up():
    import ifcopenshell.util.element

    from ifcwizard.nodes.structure import SortIntoStoreys

    model, storeys, walls = _storey_model()
    # 2.95 m: 5 cm below storey B (3 m) -> B with 10 cm tolerance, A without
    walls["first"].ObjectPlacement.RelativePlacement.Location.Coordinates = (0.0, 0.0, 2950.0)
    SortIntoStoreys("s").run(model, [walls["first"]], "placement", 0.1)
    assert ifcopenshell.util.element.get_container(walls["first"]) == storeys[2]
    SortIntoStoreys("s").run(model, [walls["first"]], "placement", 0.0)
    assert ifcopenshell.util.element.get_container(walls["first"]) == storeys[1]
