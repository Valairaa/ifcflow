# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Build examples/sample_building.ifc: a small house for the wizard's tasks.

It has on purpose what real models often have, so every task of the wizard
can be tried on it:

* three storeys with inconsistent names ("Keller", "Erdgeschoss", "OG 1")
* walls and slabs with material layers (layer model)
* spaces of two apartments, Pset_SpaceCommon.Reference (zone model)
* two columns exported as IfcBuildingElementProxy named "Stütze" (classes)
* one upper-floor wall that sits in the ground floor storey (sorting)
* no base quantities yet

Run:  uv run python tools/make_sample_building.py
"""

from __future__ import annotations

import random
import uuid
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.guid
import ifcopenshell.util.element
import numpy as np

OUT = Path(__file__).parent.parent / "examples" / "sample_building.ifc"
WIDTH, DEPTH = 10.0, 8.0  # footprint in metres


def build() -> ifcopenshell.file:
    """The sample building (IFC4, millimetres)."""
    rng = random.Random(7)
    f = ifcopenshell.file(schema="IFC4")

    def create(ifc_class: str, name: str, **kwargs) -> ifcopenshell.entity_instance:
        element = ifcopenshell.api.root.create_entity(f, ifc_class=ifc_class, name=name, **kwargs)
        element.GlobalId = ifcopenshell.guid.compress(uuid.UUID(int=rng.getrandbits(128)).hex)
        return element

    project = create("IfcProject", "IFC Wizard sample building")
    ifcopenshell.api.unit.assign_unit(f)  # millimetres
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(
        f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
    )
    site, building = create("IfcSite", "Grundstück"), create("IfcBuilding", "Haus")
    ifcopenshell.api.aggregate.assign_object(f, products=[site], relating_object=project)
    ifcopenshell.api.aggregate.assign_object(f, products=[building], relating_object=site)

    storeys = {}
    for name, elevation in (("Keller", -3.0), ("Erdgeschoss", 0.0), ("OG 1", 3.0)):
        storey = create("IfcBuildingStorey", name)
        storey.Elevation = elevation * 1000
        matrix = np.eye(4)
        matrix[2, 3] = elevation
        ifcopenshell.api.geometry.edit_object_placement(f, product=storey, matrix=matrix)
        ifcopenshell.api.aggregate.assign_object(f, products=[storey], relating_object=building)
        storeys[name] = storey

    def layer_set(name: str, layers: list[tuple[str, float]]) -> ifcopenshell.entity_instance:
        api = ifcopenshell.api.material
        result = api.add_material_set(f, name=name, set_type="IfcMaterialLayerSet")
        for material, thickness in layers:
            existing = next((m for m in f.by_type("IfcMaterial") if m.Name == material), None)
            layer = api.add_layer(
                f, layer_set=result, material=existing or api.add_material(f, name=material)
            )
            api.edit_layer(f, layer=layer, attributes={"LayerThickness": thickness * 1000})
        return result

    outer = layer_set(
        "AW 36", [("Innenputz", 0.01), ("Beton", 0.18), ("Dämmung", 0.16), ("Aussenputz", 0.01)]
    )
    inner = layer_set("IW 12", [("Gips", 0.0125), ("Holz", 0.095), ("Gips", 0.0125)])
    basement = layer_set("KW 25", [("Beton", 0.25)])
    floor = layer_set("Decke 30", [("Beton", 0.22), ("Unterlagsboden", 0.06), ("Parkett", 0.02)])

    def box(ifc_class, name, x, y, z, length, height, thickness, angle=0.0, **kwargs):
        element = create(ifc_class, name, **kwargs)
        rep = ifcopenshell.api.geometry.add_wall_representation(
            f, context=body, length=length, height=height, thickness=thickness
        )
        ifcopenshell.api.geometry.assign_representation(f, product=element, representation=rep)
        matrix = np.eye(4)
        matrix[:3, 3] = (x, y, z)
        c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        matrix[:3, :3] = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
        ifcopenshell.api.geometry.edit_object_placement(f, product=element, matrix=matrix)
        return element

    def with_layers(element, layers, direction="AXIS2"):
        ifcopenshell.api.material.assign_material(
            f, products=[element], type="IfcMaterialLayerSetUsage", material=layers
        )
        usage = ifcopenshell.util.element.get_material(element, should_skip_usage=False)
        usage.LayerSetDirection = direction
        return element

    contained: dict[str, list] = {name: [] for name in storeys}

    def walls_around(storey: str, z: float, height: float, layers, thickness: float, label: str):
        t = thickness
        made = [
            box("IfcWall", f"{label} Süd", 0, 0, z, WIDTH, height, t),
            box("IfcWall", f"{label} Nord", WIDTH, DEPTH, z, WIDTH, height, t, angle=180),
            box("IfcWall", f"{label} West", 0, DEPTH, z, DEPTH, height, t, angle=-90),
            box("IfcWall", f"{label} Ost", WIDTH, 0, z, DEPTH, height, t, angle=90),
        ]
        for wall in made:
            with_layers(wall, layers)
            pset = ifcopenshell.api.pset.add_pset(f, product=wall, name="Pset_WallCommon")
            ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"IsExternal": True})
            contained[storey].append(wall)
        return made

    walls_around("Keller", -3.0, 2.7, basement, 0.25, "KW")
    walls_around("Erdgeschoss", 0.0, 2.7, outer, 0.36, "AW EG")
    upper = walls_around("OG 1", 3.0, 2.7, outer, 0.36, "AW OG")
    # A modelling mistake to fix with "Sort into Storeys": an OG wall in the EG storey.
    contained["OG 1"].remove(upper[0])
    contained["Erdgeschoss"].append(upper[0])
    inner_wall = box("IfcWall", "IW EG", 5.0, 0.36, 0.0, DEPTH - 0.72, 2.7, 0.12, angle=90)
    contained["Erdgeschoss"].append(with_layers(inner_wall, inner))

    for storey, z in (("Erdgeschoss", -0.3), ("OG 1", 2.7)):
        slab = box(
            "IfcSlab", f"Decke über {'Keller' if z < 0 else 'EG'}", 0, 0, z, WIDTH, 0.3, DEPTH
        )
        contained[storey].append(with_layers(slab, floor, direction="AXIS3"))

    for index, x in enumerate((3.0, 7.0), start=1):
        column = box("IfcBuildingElementProxy", f"Stütze {index}", x, 4.0, -3.0, 0.3, 2.7, 0.3)
        contained["Keller"].append(column)

    for storey, z, apartment in (("Erdgeschoss", 0.0, "Wohnung 1"), ("OG 1", 3.0, "Wohnung 2")):
        for name, x0, x1 in (("Wohnen", 0.36, 4.94), ("Zimmer", 5.06, 9.64)):
            space = box("IfcSpace", name, x0, 0.36, z, x1 - x0, 2.4, DEPTH - 0.72)
            space.LongName = f"{name} {apartment}"
            pset = ifcopenshell.api.pset.add_pset(f, product=space, name="Pset_SpaceCommon")
            ifcopenshell.api.pset.edit_pset(f, pset=pset, properties={"Reference": apartment})
            ifcopenshell.api.aggregate.assign_object(
                f, products=[space], relating_object=storeys[storey]
            )

    for storey, products in contained.items():
        ifcopenshell.api.spatial.assign_container(
            f, products=products, relating_structure=storeys[storey]
        )
    # Reproducible file: stable ids also for the relationships the API created,
    # and a fixed time stamp in the header.
    for entity in sorted(f.by_type("IfcRoot"), key=lambda e: e.id()):
        if entity.is_a("IfcRelationship"):
            entity.GlobalId = ifcopenshell.guid.compress(uuid.UUID(int=rng.getrandbits(128)).hex)
    f.header.file_name.time_stamp = "2026-01-01T00:00:00"
    return f


if __name__ == "__main__":
    build().write(str(OUT))
    print(f"Wrote {OUT}")
