# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Create examples/sample_model.ifc: a tiny IFC4 model for the examples.

Contents: project > site > building > storey "EG" with
* 4 external walls around a 10 x 6 m room and 1 internal wall
* 1 slab
* 3 pipes (IfcPipeSegment) at 2 m height: one through the internal wall,
  one through an external wall, one free (for the clash example)

GlobalIds come from a fixed random seed, so they are the same on every run
(internal step numbers like #211 may differ; the content is identical).

    uv run python tools/make_sample_model.py

The tests also call :func:`build` to get the same model in IFC2X3, IFC4 and
IFC4X3. IFC2X3 has no IfcPipeSegment, there pipes are IfcFlowSegment.
"""

from __future__ import annotations

import random
import uuid
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.guid
import numpy as np

from ifcwizard import owner

OUTPUT = Path(__file__).resolve().parent.parent / "examples" / "sample_model.ifc"


def pipe_class(schema: str) -> str:
    """IFC class of the pipes in this schema."""
    return "IfcFlowSegment" if schema == "IFC2X3" else "IfcPipeSegment"


def build(schema: str = "IFC4") -> ifcopenshell.file:
    """Build the sample model in the given schema (IFC2X3, IFC4 or IFC4X3)."""
    owner.install()  # IFC2X3 needs an owner history
    rng = random.Random(42)

    def stable_guid() -> str:
        return ifcopenshell.guid.compress(uuid.UUID(int=rng.getrandbits(128)).hex)

    f = ifcopenshell.file(schema=schema)

    def create(ifc_class: str, name: str) -> ifcopenshell.entity_instance:
        element = ifcopenshell.api.root.create_entity(f, ifc_class=ifc_class, name=name)
        element.GlobalId = stable_guid()
        return element

    project = create("IfcProject", "IFC Wizard sample")
    ifcopenshell.api.unit.assign_unit(f)
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    site, building, storey = (
        create("IfcSite", "Site"),
        create("IfcBuilding", "Building"),
        create("IfcBuildingStorey", "EG"),
    )
    ifcopenshell.api.aggregate.assign_object(f, products=[site], relating_object=project)
    ifcopenshell.api.aggregate.assign_object(f, products=[building], relating_object=site)
    ifcopenshell.api.aggregate.assign_object(f, products=[storey], relating_object=building)

    def box(ifc_class, name, x, y, z, length, height, thickness, along_y=False):
        element = create(ifc_class, name)
        rep = ifcopenshell.api.geometry.add_wall_representation(
            f, context=body, length=length, height=height, thickness=thickness
        )
        ifcopenshell.api.geometry.assign_representation(f, product=element, representation=rep)
        matrix = np.eye(4)
        matrix[:3, 3] = (x, y, z)
        if along_y:  # rotate 90° around Z
            matrix[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        ifcopenshell.api.geometry.edit_object_placement(f, product=element, matrix=matrix)
        return element

    walls = [
        (box("IfcWall", "Wall South", 0, 0, 0, 10, 3, 0.3), True),
        (box("IfcWall", "Wall North", 0, 5.7, 0, 10, 3, 0.3), True),
        (box("IfcWall", "Wall West", 0.3, 0, 0, 6, 3, 0.3, along_y=True), True),
        (box("IfcWall", "Wall East", 10, 0, 0, 6, 3, 0.3, along_y=True), True),
        (box("IfcWall", "Wall Inside", 5.15, 0.3, 0, 5.4, 3, 0.15, along_y=True), False),
    ]
    for wall, external in walls:
        pset = ifcopenshell.api.pset.add_pset(f, product=wall, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(
            f, pset=pset, properties={"IsExternal": external, "LoadBearing": external}
        )
    slab = box("IfcSlab", "Slab EG", 0, 0, -0.25, 10, 0.25, 6)
    pipes = [
        box(pipe_class(schema), "Pipe through inside wall", 3, 2, 2, 4, 0.1, 0.1),
        box(pipe_class(schema), "Pipe through north wall", 8, 4, 2, 3, 0.1, 0.1, along_y=True),
        box(pipe_class(schema), "Pipe free", 1, 1, 2, 2, 0.1, 0.1),
    ]
    ifcopenshell.api.spatial.assign_container(
        f, products=[w for w, _ in walls] + [slab] + pipes, relating_structure=storey
    )
    # Reproducible file: stable ids also for the relationships the API created,
    # and a fixed time stamp in the header.
    for entity in sorted(f.by_type("IfcRoot"), key=lambda e: e.id()):
        if entity.is_a("IfcRelationship"):
            entity.GlobalId = stable_guid()
    f.header.file_name.time_stamp = "2026-01-01T00:00:00"
    return f


def main() -> None:
    """Build the IFC4 sample model and write it to examples/."""
    build("IFC4").write(str(OUTPUT))
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
