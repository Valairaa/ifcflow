# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Build and take apart IFC elements, like "Construct" / "Deconstruct" in Grasshopper.

* **Deconstruct Element** explodes an element into its parts: class, name,
  type, storey, property sets, materials, position. Each part is an output
  that can be wired into other nodes.
* **Create Element** does the opposite: class + name + geometry + storey +
  property sets in, a new IFC element out.

Together with the geometry nodes this allows, for example::

    walls ─> Element Geometry ─> Boolean (union) ─> Create Element ─> Save IFC
      └──> Deconstruct ─ psets ─────────────────────────┘ (keep the properties)
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.representation
import ifcopenshell.util.unit
import numpy as np

from ifcwizard import owner
from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.mesh import Mesh
from ifcwizard.nodes.ifc import write_property

DEFAULT_CLASS = "IfcBuildingElementProxy"
owner.install()  # also when this module is used without load_builtin_nodes


def body_context(file: ifcopenshell.file) -> ifcopenshell.entity_instance:
    """The 3D "Body" context for shapes. Created (with project and units) if missing."""
    context = ifcopenshell.util.representation.get_context(file, "Model", "Body", "MODEL_VIEW")
    if context:
        return context
    if not file.by_type("IfcProject"):
        # A brand-new empty model: add the minimum every IFC model needs.
        create_entity(file, "IfcProject", "Project")
        ifcopenshell.api.unit.assign_unit(file)  # metre-based SI units (length in mm)
    model = ifcopenshell.util.representation.get_context(file, "Model")
    model = model or ifcopenshell.api.context.add_context(file, context_type="Model")
    return ifcopenshell.api.context.add_context(
        file,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model,
    )


def create_entity(
    file: ifcopenshell.file, ifc_class: str, name: str | None = None
) -> ifcopenshell.entity_instance:
    """``root.create_entity``; in IFC2X3 the owner history comes from ifcwizard/owner.py."""
    element = ifcopenshell.api.root.create_entity(file, ifc_class=ifc_class, name=name)
    if file.schema == "IFC2X3" and element.is_a("IfcSpace"):
        # Required in IFC2X3 (optional later); IfcOpenShell leaves it empty.
        element.InteriorOrExteriorSpace = element.InteriorOrExteriorSpace or "NOTDEFINED"
    return element


def iter_properties(properties: dict[str, Any] | None) -> Iterator[tuple[str, str, Any]]:
    """(pset, property, value) from either form:

    * nested, as "Get All Psets" gives it: ``{"Pset_WallCommon": {"IsExternal": True}}``
    * flat: ``{"Pset_WallCommon.IsExternal": True}``
    """
    for key, value in (properties or {}).items():
        if isinstance(value, dict):
            for prop, prop_value in value.items():
                if prop != "id" and prop_value is not None:  # "id" = step id, not a property
                    yield key, prop, prop_value
        elif "." in key and value is not None:
            pset, prop = key.split(".", 1)
            yield pset, prop, value
        elif value is not None:
            raise ValueError(f"'{key}': use 'Pset.Property' or a nested dictionary")


def _is_spatial(element: ifcopenshell.entity_instance) -> bool:
    # IFC4+: IfcSpatialElement, IFC2X3: IfcSpatialStructureElement
    return element.is_a("IfcSpatialElement") or element.is_a("IfcSpatialStructureElement")


def _default_storey(file: ifcopenshell.file) -> ifcopenshell.entity_instance | None:
    storeys = sorted(file.by_type("IfcBuildingStorey"), key=lambda e: e.id())
    return storeys[0] if storeys else None


@register_node
class CreateElement(Node):
    type_id = "ifc.create_element"
    label = "Create Element"
    category = "IFC / Elements"
    description = (
        "Creates a new IFC element with name, shape, storey and property sets. "
        "Without a storey it goes into the first storey of the model. "
        "An empty model gets a project and units automatically."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("ifc_class", PortType.STRING, default=DEFAULT_CLASS),
        Port("name", PortType.STRING, optional=True),
        Port("geometry", PortType.GEOMETRY, optional=True),
        Port("container", PortType.ELEMENT, optional=True, description="Storey or space"),
        Port(
            "properties",
            PortType.DICT,
            optional=True,
            description="e.g. the 'psets' of Deconstruct Element",
        ),
    ]
    outputs = [Port("element", PortType.ELEMENT), Port("file", PortType.IFC_FILE, passthrough=True)]

    def run(
        self,
        file: ifcopenshell.file,
        ifc_class: str,
        name: str | None,
        geometry: Mesh | None,
        container: ifcopenshell.entity_instance | None,
        properties: dict[str, Any] | None,
    ) -> dict[str, Any]:
        element = create_entity(file, ifc_class, name)
        if geometry is not None:
            if not element.is_a("IfcProduct"):
                raise ValueError(f"{ifc_class} can't have a shape (it is not an IfcProduct)")
            representation = ifcopenshell.api.geometry.add_mesh_representation(
                file,
                context=body_context(file),
                vertices=[geometry.vertices.tolist()],
                faces=[geometry.faces.tolist()],
            )
            ifcopenshell.api.geometry.assign_representation(
                file, product=element, representation=representation
            )
            # The mesh is in world coordinates, so the element sits at the origin.
            ifcopenshell.api.geometry.edit_object_placement(file, product=element, matrix=np.eye(4))
        if _is_spatial(element):
            if container is not None:  # e.g. a space inside a storey
                ifcopenshell.api.aggregate.assign_object(
                    file, products=[element], relating_object=container
                )
        elif element.is_a("IfcProduct"):
            container = container or _default_storey(file)
            if container is not None:
                ifcopenshell.api.spatial.assign_container(
                    file, products=[element], relating_structure=container
                )
        for pset, prop, value in iter_properties(properties):
            write_property(file, element, pset, prop, value)
        return {"element": element, "file": file}


@register_node
class DeconstructElement(Node):
    type_id = "ifc.deconstruct"
    label = "Deconstruct Element"
    category = "IFC / Elements"
    description = (
        "Explodes an element into its information: class, name, type, storey, "
        "property sets, materials and position (m). Wire the parts into other nodes."
    )
    inputs = [Port("element", PortType.ELEMENT)]
    outputs = [
        Port("ifc_class", PortType.STRING),
        Port("global_id", PortType.STRING),
        Port("name", PortType.STRING),
        Port("description", PortType.STRING),
        Port("object_type", PortType.STRING),
        Port("tag", PortType.STRING),
        Port("predefined_type", PortType.STRING),
        Port("type", PortType.ELEMENT),
        Port("container", PortType.ELEMENT, description="Storey or space"),
        Port("psets", PortType.DICT),
        Port("materials", PortType.STRING),
        Port("location", PortType.ANY, description="[x, y, z] in metres"),
    ]

    def run(self, element: ifcopenshell.entity_instance) -> dict[str, Any]:
        location = None
        placement = getattr(element, "ObjectPlacement", None)
        if placement is not None:
            scale = ifcopenshell.util.unit.calculate_unit_scale(element.file)
            matrix = ifcopenshell.util.placement.get_local_placement(placement)
            location = [float(v) * scale for v in matrix[:3, 3]]
        container = ifcopenshell.util.element.get_container(element)
        if container is None and _is_spatial(element):
            container = ifcopenshell.util.element.get_aggregate(element)
        return {
            "ifc_class": element.is_a(),
            "global_id": getattr(element, "GlobalId", None),
            "name": getattr(element, "Name", None),
            "description": getattr(element, "Description", None),
            "object_type": getattr(element, "ObjectType", None),
            "tag": getattr(element, "Tag", None),
            "predefined_type": ifcopenshell.util.element.get_predefined_type(element),
            "type": ifcopenshell.util.element.get_type(element),
            "container": container,
            "psets": ifcopenshell.util.element.get_psets(element),
            "materials": [
                m.Name
                for m in ifcopenshell.util.element.get_materials(element)
                if m.is_a("IfcMaterial")
            ],
            "location": location,
        }


@register_node
class RemoveElements(Node):
    type_id = "ifc.remove_elements"
    label = "Remove Elements"
    category = "IFC / Elements"
    description = (
        "Deletes elements from the model, with their shape and relations "
        "(e.g. the original walls after melting them into one)."
    )
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port("elements", PortType.ELEMENT, access=Access.LIST),
    ]
    outputs = [Port("count", PortType.NUMBER), Port("file", PortType.IFC_FILE, passthrough=True)]

    def run(self, file: ifcopenshell.file, elements: Any) -> dict[str, Any]:
        items = elements if isinstance(elements, list) else [elements]
        ids = list(dict.fromkeys(e.id() for e in items if e is not None))
        for step_id in ids:
            # removing an element may remove others of the list too (e.g. a wall its
            # openings): their old objects are gone then, so each one is looked up again
            try:
                element = file.by_id(step_id)
            except RuntimeError:
                continue
            ifcopenshell.api.root.remove_product(file, product=element)
        return {"count": len(ids), "file": file}
