# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Layer model: split layered elements (walls, slabs, roofs) into one part per layer.

An element with a material layer set (e.g. plaster 15 / concrete 200 /
insulation 160) gets one ``IfcBuildingElementPart`` per layer, with the
layer's material and its own shape, attached to the element (IfcRelAggregates).
That gives volumes per material, e.g. for life cycle assessment or costs.

How a layer is found: the layer set usage says along which local axis of the
element the layers lie (walls: across the wall = local Y, slabs: local Z),
where the first layer starts (offset from the reference line) and in which
direction they follow each other. Each layer is the part of the element's
shape (openings already cut) between two planes, cut with IfcOpenShell's own
kernel (see mesh.boolean), so it also works in the browser.

IfcOpenShell modules covered here: ``util.element.get_material``,
``api.material``, ``api.aggregate``.
"""

from __future__ import annotations

from typing import Any

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.representation
import ifcopenshell.util.shape
import ifcopenshell.util.unit
import numpy as np

from ifcwizard.core.node import Node, Port
from ifcwizard.core.registry import register_node
from ifcwizard.core.types import Access, PortType
from ifcwizard.mesh import Mesh, boolean, box
from ifcwizard.nodes.elements import body_context

LAYER_PSET = "IfcWizard_Layer"  # not "Pset_": that prefix is reserved for the standard


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def layer_setup(element: ifcopenshell.entity_instance) -> dict[str, Any] | None:
    """Layers, axis (0/1/2), direction (+1/-1) and start offset (model units), or None.

    Uses the element's layer set usage; with only a layer set (e.g. on the
    type) walls get the usual axis Y and everything else axis Z, starting at 0.
    """
    material = ifcopenshell.util.element.get_material(element, should_skip_usage=False)
    if material is None:
        return None
    if material.is_a("IfcMaterialLayerSetUsage"):
        axis = {"AXIS1": 0, "AXIS2": 1, "AXIS3": 2}[material.LayerSetDirection]
        return {
            "layers": list(material.ForLayerSet.MaterialLayers),
            "axis": axis,
            "sense": 1 if material.DirectionSense == "POSITIVE" else -1,
            "offset": float(material.OffsetFromReferenceLine or 0.0),
        }
    if material.is_a("IfcMaterialLayerSet"):
        return {
            "layers": list(material.MaterialLayers),
            "axis": 1 if element.is_a("IfcWall") else 2,
            "sense": 1,
            "offset": 0.0,
        }
    return None


def _local_shape(element: ifcopenshell.entity_instance) -> tuple[Mesh, np.ndarray] | None:
    """The element's shape in its own axes (metres) and its placement matrix (metres)."""
    if not getattr(element, "Representation", None):
        return None
    try:
        shape = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), element)
    except RuntimeError:
        return None
    mesh = Mesh(np.array(shape.geometry.verts), np.array(shape.geometry.faces))
    if not len(mesh.faces):
        return None
    matrix = np.array(ifcopenshell.util.shape.get_shape_matrix(shape), dtype=float)
    return mesh, matrix


def _slab_between(mesh: Mesh, axis: int, low: float, high: float) -> Mesh:
    """A box that spans the whole mesh except along ``axis``, where it runs low..high."""
    margin = 1.0
    lo = mesh.vertices.min(axis=0) - margin
    hi = mesh.vertices.max(axis=0) + margin
    lo[axis], hi[axis] = low, high
    size = hi - lo
    return box(*lo, *size)


@register_node
class SplitIntoLayers(Node):
    """One part per material layer, e.g. for volumes per material."""

    type_id = "ifc.split_layers"
    label = "Split into Layers"
    category = "IFC / Elements"
    description = (
        "Layer model: every layered element (walls, slabs, roofs with a material "
        "layer set) gets one part per layer, with the layer's material and its own "
        "shape, attached to the element. 'keep shape' off: the element keeps all "
        "its data but shows its shape only through the parts (no doubled geometry). "
        "Empty 'elements' = all layered elements."
    )
    docs_url = "https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/material/index.html"
    has_side_effects = True
    inputs = [
        Port("file", PortType.IFC_FILE),
        Port(
            "elements",
            PortType.ELEMENT,
            "Empty: all elements with layers",
            optional=True,
            access=Access.LIST,
        ),
        Port("keep_shape", PortType.BOOLEAN, "Element keeps its own shape", default=False),
    ]
    outputs = [
        Port("parts", PortType.ELEMENT),
        Port("table", PortType.ANY, "One row per layer: element, material, thickness, volume"),
        Port("skipped", PortType.ELEMENT, "Elements without layers or without a shape"),
        Port("file", PortType.IFC_FILE, passthrough=True),
    ]

    def run(
        self, file: ifcopenshell.file, elements: Any = None, keep_shape: bool = False
    ) -> dict[str, Any]:
        candidates = [e for e in _as_list(elements) if e is not None]
        if not candidates:
            candidates = [
                e
                for e in file.by_type("IfcElement")
                if not e.is_a("IfcBuildingElementPart") and layer_setup(e) is not None
            ]
        scale = ifcopenshell.util.unit.calculate_unit_scale(file)
        context = body_context(file)
        parts, rows, skipped = [], [], []
        for element in candidates:
            setup = layer_setup(element)
            local = _local_shape(element)
            if setup is None or local is None or not setup["layers"]:
                skipped.append(element)
                continue
            mesh, matrix = local
            axis, sense = setup["axis"], setup["sense"]
            start = setup["offset"] * scale
            element_parts = []
            for index, layer in enumerate(setup["layers"], start=1):
                thickness = float(layer.LayerThickness or 0.0) * scale
                end = start + sense * thickness
                if thickness <= 0:
                    continue
                piece = boolean(
                    [mesh], [_slab_between(mesh, axis, min(start, end), max(start, end))],
                    "intersection",
                )  # fmt: skip
                start = end
                material_name = layer.Material.Name if layer.Material else None
                volume = piece.volume if piece is not None else 0.0
                rows.append(
                    {
                        "Element": element.Name,
                        "GlobalId": element.GlobalId,
                        "Layer": index,
                        "Material": material_name,
                        "Thickness": round(thickness, 6),
                        "Volume": round(volume, 6),
                    }
                )
                if piece is None:
                    continue  # the layer lies outside the shape (e.g. wrong offset)
                part = self._make_part(file, context, element, piece, matrix, index, layer)
                element_parts.append(part)
            if not element_parts:
                skipped.append(element)
                continue
            ifcopenshell.api.aggregate.assign_object(
                file, products=element_parts, relating_object=element
            )
            if not keep_shape:
                self._hide_body(file, element)
            parts.extend(element_parts)
        return {"parts": parts, "table": rows, "skipped": skipped, "file": file}

    @staticmethod
    def _make_part(
        file: ifcopenshell.file,
        context: ifcopenshell.entity_instance,
        element: ifcopenshell.entity_instance,
        piece: Mesh,
        matrix: np.ndarray,
        index: int,
        layer: ifcopenshell.entity_instance,
    ) -> ifcopenshell.entity_instance:
        material_name = layer.Material.Name if layer.Material else f"Layer {index}"
        part = ifcopenshell.api.root.create_entity(
            file, ifc_class="IfcBuildingElementPart", name=f"{element.Name} - {material_name}"
        )
        representation = ifcopenshell.api.geometry.add_mesh_representation(
            file,
            context=context,
            vertices=[piece.vertices.tolist()],
            faces=[piece.faces.tolist()],
        )
        ifcopenshell.api.geometry.assign_representation(
            file, product=part, representation=representation
        )
        # The piece is in the element's own axes: same placement as the element.
        ifcopenshell.api.geometry.edit_object_placement(file, product=part, matrix=matrix)
        if layer.Material is not None:
            ifcopenshell.api.material.assign_material(
                file, products=[part], type="IfcMaterial", material=layer.Material
            )
        pset = ifcopenshell.api.pset.add_pset(file, product=part, name=LAYER_PSET)
        ifcopenshell.api.pset.edit_pset(
            file,
            pset=pset,
            properties={
                "LayerIndex": index,
                "Material": material_name,
                "Thickness": float(layer.LayerThickness or 0.0),
            },
        )
        return part

    @staticmethod
    def _hide_body(file: ifcopenshell.file, element: ifcopenshell.entity_instance) -> None:
        """Remove the element's own body shape: the parts show it now."""
        body = ifcopenshell.util.representation.get_representation(
            element, "Model", "Body", "MODEL_VIEW"
        )
        if body is not None:
            ifcopenshell.api.geometry.unassign_representation(
                file, product=element, representation=body
            )
            ifcopenshell.api.geometry.remove_representation(file, representation=body)
