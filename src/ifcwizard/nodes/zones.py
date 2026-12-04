# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Zone model: zones with their own volume, made from the spaces of a model.

Spaces are grouped by a value (e.g. apartment, fire compartment, use). Per
group the model gets:

* an ``IfcZone``: the group of spaces (in every schema),
* an ``IfcSpatialZone`` (IFC4 and IFC4X3): a body that melts the volumes of
  the spaces into one shape, with a purpose such as THERMAL or FIRESAFETY,
  referenced in the storeys of its spaces. IFC2X3 has no such class, so
  there only the IfcZone with its values is written (no silent conversion).

Floor area (m², sum of the spaces seen from above) and volume (m³) are
written as a property set on both and returned as a table.

IfcOpenShell modules covered here: ``api.group``, ``api.spatial.reference_structure``.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.util.element
import numpy as np

from ifcwizard.condition import ElementValues
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.mesh import Mesh, boolean, element_mesh
from ifcwizard.nodes.elements import body_context

ZONE_PSET = "IfcWizard_Zone"  # not "Pset_": that prefix is reserved for the standard
PURPOSES = (
    "OCCUPANCY",
    "THERMAL",
    "FIRESAFETY",
    "VENTILATION",
    "LIGHTING",
    "SECURITY",
    "CONSTRUCTION",
    "TRANSPORT",
    "USERDEFINED",
)


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def floor_area(mesh: Mesh) -> float:
    """Area seen from above (m²): the faces that point up, projected onto the floor."""
    tri = mesh.vertices[mesh.faces]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    length = np.linalg.norm(cross, axis=1)
    up = cross[:, 2] > 0.5 * np.maximum(length, 1e-12)
    return float(cross[up, 2].sum() / 2)


def _storey_of(element: ifcopenshell.entity_instance) -> ifcopenshell.entity_instance | None:
    parent = ifcopenshell.util.element.get_aggregate(element)
    while parent is not None and not parent.is_a("IfcBuildingStorey"):
        parent = ifcopenshell.util.element.get_aggregate(parent)
    return parent


def _melt(meshes: list[Mesh]) -> list[Mesh]:
    """One shape from all space volumes; the separate volumes if the kernel can't melt them."""
    if len(meshes) < 2:
        return meshes
    try:
        merged = boolean(meshes, [], "union")
    except (RuntimeError, ValueError):
        return meshes
    return [merged] if merged is not None else meshes


@register_node
class ZonesFromSpaces(Node):
    """Zones (group + volume) from the spaces of a model, grouped by a value."""

    type_id = "ifc.zones_from_spaces"
    label = "Zones from Spaces"
    category = "IFC / Structure"
    description = (
        "Zone model from the space model: spaces with the same value in 'group by' "
        "(e.g. 'Pset_SpaceCommon.Reference', 'LongName' or your own property such "
        "as the apartment) become one zone, with the spaces melted into one volume "
        "(IFC4+: IfcSpatialZone with a purpose such as THERMAL) and their floor "
        "area and volume. Spaces without a value are skipped. Empty 'spaces' = all."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("spaces", PortType.ELEMENT, "Empty: all spaces", optional=True, access=Access.LIST),
        Port("group_by", PortType.STRING, "Attribute or Pset.Property", default="LongName"),
        Port("purpose", PortType.STRING, default=PURPOSES[0], options=PURPOSES),
        Port("melt", PortType.BOOLEAN, "Melt the space volumes into one shape", default=True),
    ]
    outputs = [
        Port("zones", PortType.ELEMENT, "IfcZone groups"),
        Port("volumes", PortType.ELEMENT, "IfcSpatialZone bodies (IFC4+)"),
        Port("table", PortType.ANY, "Zone, spaces, floor area (m²), volume (m³)"),
        Port("skipped", PortType.ELEMENT, "Spaces without a value or without a shape"),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self,
        file: ifcopenshell.file,
        spaces: Any = None,
        group_by: str = "LongName",
        purpose: str = PURPOSES[0],
        melt: bool = True,
    ) -> dict[str, Any]:
        if purpose not in PURPOSES:
            raise ValueError(f"Unknown purpose '{purpose}'")
        items = [s for s in _as_list(spaces) if s is not None] or sorted(
            file.by_type("IfcSpace"), key=lambda s: s.id()
        )
        if not items:
            raise ValueError("The model has no spaces")
        groups: dict[str, list[tuple[ifcopenshell.entity_instance, Mesh]]] = {}
        skipped = []
        for space in items:
            value = ElementValues(space).get(str(group_by).strip())
            mesh = element_mesh(space)
            if value in (None, "") or mesh is None:
                skipped.append(space)
                continue
            groups.setdefault(str(value), []).append((space, mesh))

        with_volume = file.schema != "IFC2X3"  # IfcSpatialZone exists from IFC4 on
        context = body_context(file) if with_volume else None
        zones, volumes, table = [], [], []
        for name, members in groups.items():
            members_spaces = [space for space, _ in members]
            meshes = [mesh for _, mesh in members]
            area = sum(floor_area(m) for m in meshes)
            bodies = _melt(meshes) if melt else meshes
            volume = sum(b.volume for b in bodies)
            values = {
                "SpaceCount": len(members),
                "FloorArea": round(area, 6),
                "Volume": round(volume, 6),
            }

            zone = ifcopenshell.api.root.create_entity(file, ifc_class="IfcZone", name=name)
            ifcopenshell.api.group.assign_group(file, products=members_spaces, group=zone)
            self._write_values(file, zone, values)
            zones.append(zone)
            if with_volume:
                volumes.append(
                    self._spatial_zone(file, context, name, purpose, bodies, members_spaces, values)
                )
            table.append(
                {
                    "Zone": name,
                    "Spaces": len(members),
                    "FloorArea": round(area, 3),
                    "Volume": round(volume, 3),
                }
            )
        return {
            "zones": zones,
            "volumes": volumes,
            "table": table,
            "skipped": skipped,
            "file": file,
        }

    @staticmethod
    def _write_values(
        file: ifcopenshell.file, product: ifcopenshell.entity_instance, values: dict[str, Any]
    ) -> None:
        pset = ifcopenshell.api.pset.add_pset(file, product=product, name=ZONE_PSET)
        ifcopenshell.api.pset.edit_pset(file, pset=pset, properties=values)

    def _spatial_zone(
        self,
        file: ifcopenshell.file,
        context: ifcopenshell.entity_instance,
        name: str,
        purpose: str,
        bodies: list[Mesh],
        spaces: list[ifcopenshell.entity_instance],
        values: dict[str, Any],
    ) -> ifcopenshell.entity_instance:
        zone = ifcopenshell.api.root.create_entity(
            file, ifc_class="IfcSpatialZone", name=name, predefined_type=purpose
        )
        representation = ifcopenshell.api.geometry.add_mesh_representation(
            file,
            context=context,
            vertices=[b.vertices.tolist() for b in bodies],
            faces=[b.faces.tolist() for b in bodies],
        )
        ifcopenshell.api.geometry.assign_representation(
            file, product=zone, representation=representation
        )
        # The bodies are in world coordinates, so the zone sits at the origin.
        ifcopenshell.api.geometry.edit_object_placement(file, product=zone, matrix=np.eye(4))
        storeys = {s.id(): s for s in (_storey_of(space) for space in spaces) if s is not None}
        for storey in storeys.values():
            ifcopenshell.api.spatial.reference_structure(
                file, products=[zone], relating_structure=storey
            )
        self._write_values(file, zone, values)
        return zone
