# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Tests for the clash check (real geometry)."""

from __future__ import annotations

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.unit
import numpy as np
import pytest

from ifcwizard.core import Edge, Engine, Graph, NodeInstance


@pytest.fixture
def pipes_and_walls(tmp_path):
    """One wall, one pipe crossing it, one pipe far away, one pipe 0.1 m next to it."""
    f = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject")
    ifcopenshell.api.unit.assign_unit(f)
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )

    def box(ifc_class, name, x, y, rotate=False):
        element = ifcopenshell.api.root.create_entity(f, ifc_class=ifc_class, name=name)
        rep = ifcopenshell.api.geometry.add_wall_representation(
            f, context=body, length=5, height=3, thickness=0.3
        )
        ifcopenshell.api.geometry.assign_representation(f, product=element, representation=rep)
        matrix = np.eye(4)
        matrix[0, 3], matrix[1, 3] = x, y
        if rotate:
            matrix[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        ifcopenshell.api.geometry.edit_object_placement(f, product=element, matrix=matrix)

    box("IfcWall", "Wall", 0, 0)  # occupies y 0..0.3
    box("IfcPipeSegment", "Crossing pipe", 2, -1, rotate=True)
    box("IfcPipeSegment", "Far pipe", 20, 20)
    box("IfcPipeSegment", "Near pipe", 0, 0.4)  # 0.1 m gap to the wall
    path = tmp_path / "clash.ifc"
    f.write(str(path))
    return path


def clash_graph(path, clearance=0.0):
    return Graph(
        nodes=[
            NodeInstance("load", "ifc.load", values={"path": str(path)}),
            NodeInstance("pipes", "ifc.select", values={"query": "IfcPipeSegment"}),
            NodeInstance("walls", "ifc.select", values={"query": "IfcWall"}),
            NodeInstance("clash", "check.clash", values={"clearance": clearance}),
        ],
        edges=[
            Edge("load", "file", "pipes", "file"),
            Edge("load", "file", "walls", "file"),
            Edge("load", "file", "clash", "file"),
            Edge("pipes", "elements", "clash", "group_a"),
            Edge("walls", "elements", "clash", "group_b"),
        ],
    )


def test_crossing_pipe_is_found(pipes_and_walls):
    result = Engine().run(clash_graph(pipes_and_walls))["clash"]
    assert result.status == "ok", result.error
    assert [r["A Name"] for r in result.outputs["clashes"]] == ["Crossing pipe"]
    assert result.outputs["clashes"][0]["B Name"] == "Wall"


def test_clearance_also_reports_elements_that_are_too_close(pipes_and_walls):
    result = Engine().run(clash_graph(pipes_and_walls, clearance=0.2))["clash"]
    assert sorted(r["A Name"] for r in result.outputs["clashes"]) == ["Crossing pipe", "Near pipe"]
