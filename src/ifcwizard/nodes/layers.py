# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""Layer model: split layered elements (walls, slabs, roofs) into one part per layer.

An element with a material layer set (e.g. plaster 15 / concrete 200 /
insulation 160) gets one ``IfcBuildingElementPart`` per layer, with the
layer's material and its own shape, attached to the element (IfcRelAggregates).
That gives volumes per material, e.g. for life cycle assessment or costs.

Two ways an IFC file describes layers:

* **Material layer set** (most authoring exports): the layer set usage says
  along which local axis of the element the layers lie (walls: across the
  wall = local Y, slabs: local Z), where the first layer starts (offset from
  the reference line) and in which direction they follow each other. Each
  layer is the part of the element's shape (openings already cut) between two
  planes, cut with IfcOpenShell's own kernel (see mesh.boolean), so it also
  works in the browser.
* **Constituent set with shape aspects** (IFC4 reference view, e.g. ArchiCAD
  or Solibri coordination exports): the shape of each layer is already in the
  model, as a shape aspect named like the constituent. The part is shown by
  that shape (shared, not copied: fast in big models); the thickness comes
  from the element's quantities.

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
import ifcopenshell.guid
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
# Names of quantities that give a layer's thickness (lower case, part of the name).
THICKNESS_WORDS = ("width", "thickness", "dicke", "épaisseur", "epaisseur")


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


def constituent_layers(
    element: ifcopenshell.entity_instance,
) -> list[tuple[ifcopenshell.entity_instance, ifcopenshell.entity_instance]] | None:
    """(constituent, its body shape) per layer of a constituent set with shape aspects, or None."""
    material = ifcopenshell.util.element.get_material(element)
    shape = getattr(element, "Representation", None)
    if material is None or not material.is_a("IfcMaterialConstituentSet") or shape is None:
        return None
    aspects = {a.Name: a for a in getattr(shape, "HasShapeAspects", None) or []}
    layers = []
    for constituent in material.MaterialConstituents or []:
        aspect = aspects.get(constituent.Name)
        bodies = [
            rep
            for rep in (aspect.ShapeRepresentations if aspect else [])
            if rep.RepresentationIdentifier == "Body" and rep.Items
        ]
        if bodies:
            layers.append((constituent, bodies[0]))
    return layers or None


def _constituent_thicknesses(element: ifcopenshell.entity_instance) -> dict[str, float]:
    """Thickness per constituent name from the element's quantities (model units).

    Exports write it as a complex quantity named like the constituent, with a
    length such as 'Width' (Qto_...BaseQuantities) or 'Schichtdicke'. Other
    lengths (e.g. a height) are not taken for a thickness.
    """
    found: dict[str, float] = {}
    for rel in getattr(element, "IsDefinedBy", None) or []:
        quantities = getattr(rel, "RelatingPropertyDefinition", None)
        if quantities is None or not quantities.is_a("IfcElementQuantity"):
            continue
        for complex_quantity in quantities.Quantities:
            if not complex_quantity.is_a("IfcPhysicalComplexQuantity"):
                continue
            if complex_quantity.Name in found:
                continue
            for quantity in complex_quantity.HasQuantities:
                name = (quantity.Name or "").casefold()
                if quantity.is_a("IfcQuantityLength") and any(w in name for w in THICKNESS_WORDS):
                    found[complex_quantity.Name] = float(quantity.LengthValue)
                    break
    return found


def _mesh_volume(items: list[ifcopenshell.entity_instance], scale: float) -> float | None:
    """Volume (m³) of closed tessellated shapes, straight from their polygons.

    Divergence theorem over fan triangles of each face: exact for planar faces,
    also non-convex ones; holes of faces are subtracted. No geometry kernel
    needed. None if an item isn't a tessellated shape.
    """
    total = 0.0
    for item in items:
        if not item.is_a("IfcTessellatedFaceSet"):
            return None
        points = np.asarray(item.Coordinates.CoordList, dtype=float) * scale
        if item.is_a("IfcTriangulatedFaceSet"):
            loops, holes = [list(t) for t in item.CoordIndex], []
        else:
            loops, holes = [], []
            for face in item.Faces:
                loops.append(list(face.CoordIndex))
                inner = getattr(face, "InnerCoordIndices", None)
                if inner:
                    holes.append((loops[-1], [list(i) for i in inner]))
        fans = [
            (loop[0], a, b) for loop in loops for a, b in zip(loop[1:-1], loop[2:], strict=True)
        ]
        if fans:
            v0, v1, v2 = (points[np.asarray(column) - 1] for column in zip(*fans, strict=True))
            total += float(np.einsum("ij,ij->", v0, np.cross(v1, v2))) / 6
        for outer, inner in holes:  # rare: subtract each hole, turned against its face
            normal = _newell(points[np.asarray(outer) - 1])
            for hole in inner:
                ring = points[np.asarray(hole) - 1]
                part = float(ring[0] @ _newell(ring)) / 6
                total -= part if _newell(ring) @ normal > 0 else -part
    return abs(total)


def _newell(ring: np.ndarray) -> np.ndarray:
    """Normal of a polygon, its length twice the area (Newell's method)."""
    return np.cross(ring, np.roll(ring, -1, axis=0)).sum(axis=0)


def _add_parts(
    file: ifcopenshell.file,
    whole: ifcopenshell.entity_instance,
    parts: list[ifcopenshell.entity_instance],
) -> None:
    """Attach parts to an element (IfcRelAggregates) without moving them.

    The IfcOpenShell API would also recompute every part's placement, which
    is slow in big models; the parts are already placed relative to it.
    """
    for rel in getattr(whole, "IsDecomposedBy", None) or []:
        if rel.is_a("IfcRelAggregates"):
            rel.RelatedObjects = [*rel.RelatedObjects, *parts]
            return
    file.create_entity(
        "IfcRelAggregates",
        GlobalId=ifcopenshell.guid.new(),
        RelatingObject=whole,
        RelatedObjects=parts,
    )  # IFC2X3 owner history: filled in when saving (owner.fill_missing)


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
                if not e.is_a("IfcBuildingElementPart")
                and (layer_setup(e) is not None or constituent_layers(e) is not None)
            ]
            if not candidates:
                raise ValueError(
                    "No element has material layers: the model has no material layer sets "
                    "(IfcMaterialLayerSet) and no constituent sets with a shape per layer"
                )
        scale = ifcopenshell.util.unit.calculate_unit_scale(file)
        context = body_context(file)
        parts, rows, skipped = [], [], []
        by_material: dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]] = {}
        for element in candidates:
            from_aspects = constituent_layers(element)
            if from_aspects is not None and layer_setup(element) is None:
                element_parts = self._parts_from_aspects(
                    file, element, from_aspects, scale, rows, by_material
                )
                _add_parts(file, element, element_parts)
                if not keep_shape:
                    self._release_body(file, element, from_aspects)
                parts.extend(element_parts)
                continue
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
        for material, material_parts in by_material.items():  # one call per material: fast
            ifcopenshell.api.material.assign_material(
                file, products=material_parts, type="IfcMaterial", material=material
            )
        return {"parts": parts, "table": rows, "skipped": skipped, "file": file}

    @staticmethod
    def _parts_from_aspects(
        file: ifcopenshell.file,
        element: ifcopenshell.entity_instance,
        layers: list[tuple[ifcopenshell.entity_instance, ifcopenshell.entity_instance]],
        scale: float,
        rows: list[dict[str, Any]],
        by_material: dict[ifcopenshell.entity_instance, list[ifcopenshell.entity_instance]],
    ) -> list[ifcopenshell.entity_instance]:
        """One part per constituent, shown by the constituent's own shape representation.

        The part uses the shape aspect's representation itself (no copy: copying and
        deleting shapes is slow in big models); materials are assigned later, in one
        call per material (``by_material``).
        """
        parts = []
        thicknesses = _constituent_thicknesses(element)
        for index, (constituent, shape) in enumerate(layers, start=1):
            material = constituent.Material
            material_name = material.Name if material else constituent.Name
            thickness = thicknesses.get(constituent.Name)
            volume = _mesh_volume(list(shape.Items), scale)
            rows.append(
                {
                    "Element": element.Name,
                    "GlobalId": element.GlobalId,
                    "Layer": index,
                    "Material": material_name,
                    "Thickness": round(thickness * scale, 6) if thickness is not None else None,
                    "Volume": round(volume, 6) if volume is not None else None,
                }
            )
            part = ifcopenshell.api.root.create_entity(
                file, ifc_class="IfcBuildingElementPart", name=f"{element.Name} - {material_name}"
            )
            part.Representation = file.createIfcProductDefinitionShape(None, None, [shape])
            # the shape is in the element's own axes: placed relative to the element
            part.ObjectPlacement = file.createIfcLocalPlacement(
                element.ObjectPlacement,
                file.createIfcAxis2Placement3D(file.createIfcCartesianPoint((0.0, 0.0, 0.0))),
            )
            if material is not None:
                by_material.setdefault(material, []).append(part)
            pset = ifcopenshell.api.pset.add_pset(file, product=part, name=LAYER_PSET)
            properties: dict[str, Any] = {"LayerIndex": index, "Material": material_name}
            if thickness is not None:
                properties["Thickness"] = thickness
            ifcopenshell.api.pset.edit_pset(file, pset=pset, properties=properties)
            parts.append(part)
        return parts

    @staticmethod
    def _release_body(
        file: ifcopenshell.file,
        element: ifcopenshell.entity_instance,
        layers: list[tuple[ifcopenshell.entity_instance, ifcopenshell.entity_instance]],
    ) -> None:
        """The element shows through its parts: its body keeps only shapes no layer has.

        The shapes themselves stay (the parts use them); only the element's own
        body representation goes, if nothing is left in it. If the body was its
        only representation, the element lets go of its shape (an IFC shape
        needs at least one representation; the layers' shape aspects keep it).
        """
        shape = element.Representation
        body = next(
            (r for r in shape.Representations if r.RepresentationIdentifier == "Body"), None
        )
        if body is None:
            return
        in_layers = {item.id() for _, layer_shape in layers for item in layer_shape.Items}
        rest = [item for item in body.Items if item.id() not in in_layers]
        if rest:
            body.Items = rest
        elif len(shape.Representations) == 1:
            element.Representation = None
        else:
            shape.Representations = [r for r in shape.Representations if r != body]
            file.remove(body)  # not deep: its shapes belong to the parts now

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
