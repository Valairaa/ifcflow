# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Shared test helpers (pytest loads this file automatically)."""

from __future__ import annotations

import ifcopenshell
import ifcopenshell.api.pset
import ifcopenshell.api.root
import pytest

from ifcwizard.nodes import load_builtin_nodes

# Hand-written nodes only; generated nodes are tested in test_generated.py.
load_builtin_nodes(include_generated=False, include_plugins=False)


@pytest.fixture
def small_model(tmp_path):
    """A tiny IFC4 file with two walls (one external) and one slab, saved to disk."""
    model = ifcopenshell.file(schema="IFC4")
    for name, external in (("Wall A", True), ("Wall B", False)):
        wall = ifcopenshell.api.root.create_entity(model, ifc_class="IfcWall", name=name)
        pset = ifcopenshell.api.pset.add_pset(model, product=wall, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(model, pset=pset, properties={"IsExternal": external})
    ifcopenshell.api.root.create_entity(model, ifc_class="IfcSlab", name="Slab")
    path = tmp_path / "small.ifc"
    model.write(str(path))
    return path
