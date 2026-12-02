# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Lukas Stöckli
"""What the 3D view shows after a run: models, shapes and vectors.

The editor's 3D view asks for the scene after each run. Like the preview in
Grasshopper, it shows

* every IFC model of the graph in its final state (after all edits), but not
  the earlier versions of a model that a node replaced with a new one (e.g.
  the model before "Convert Length Unit"),
* the shapes (geometry outputs) of all nodes,
* the vectors and points of all nodes (as arrows and dots).

Models are turned into ONE triangle buffer per model (fast to draw, one draw
call), with a table "triangle -> element" so a click can pick the element.
Tessellating a model is the slow part, so the result is kept as long as the
same, unchanged model object is in use (read-only graphs: only once).

Element ids sent with the node results (serialize.py) carry the model key,
so the editor can highlight the elements of the selected node.

Everything is in metres and world coordinates. Buffers are bytes (float32 /
uint32), which the web worker hands to the browser without copying them
into JSON.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import ifcopenshell
import numpy as np

from ifcwizard.mesh import Mesh
from ifcwizard.shapes import candidates, iter_shapes
from ifcwizard.vector import Vector

logger = logging.getLogger(__name__)

Progress = Callable[[int, int], None]  # (elements done, elements in total)
PROGRESS_INTERVAL_S = 0.25

# Classes not shown: they would hide everything else (rooms, openings).
HIDDEN_CLASSES = ("IfcSpace", "IfcOpeningElement")
# Colours for elements without their own colour (light, calm palette).
CLASS_COLORS: dict[str, tuple[float, float, float]] = {
    "IfcWall": (0.92, 0.91, 0.89),
    "IfcSlab": (0.80, 0.80, 0.82),
    "IfcRoof": (0.72, 0.42, 0.36),
    "IfcColumn": (0.78, 0.78, 0.80),
    "IfcBeam": (0.74, 0.74, 0.78),
    "IfcDoor": (0.70, 0.52, 0.36),
    "IfcWindow": (0.55, 0.75, 0.95),
    "IfcStair": (0.76, 0.74, 0.70),
    "IfcRailing": (0.55, 0.57, 0.60),
    "IfcFurniture": (0.85, 0.72, 0.52),
    "IfcPipeSegment": (0.20, 0.60, 0.95),
    "IfcPipeFitting": (0.20, 0.60, 0.95),
    "IfcDuctSegment": (0.40, 0.80, 0.60),
    "IfcDuctFitting": (0.40, 0.80, 0.60),
    "IfcFlowSegment": (0.20, 0.60, 0.95),
    "IfcCableCarrierSegment": (0.95, 0.65, 0.25),
}
DEFAULT_COLOR = (0.86, 0.86, 0.88)
TRANSPARENT_CLASSES = ("IfcWindow", "IfcPlate", "IfcCurtainWall")


def model_key(file: ifcopenshell.file) -> str:
    """A key for a model object, the same during its lifetime (see SceneCache)."""
    return f"m{id(file):x}"


@dataclass
class ModelMesh:
    """One model as triangle buffers for the 3D view."""

    key: str
    schema: str
    positions: np.ndarray  # float32 (n, 3), metres
    normals: np.ndarray  # float32 (n, 3)
    colors: np.ndarray  # float32 (n, 3), 0..1
    indices: np.ndarray  # uint32 (m, 3); first the opaque, then the transparent triangles
    transparent_from: int  # index of the first transparent triangle
    triangle_element: np.ndarray  # uint32 (m,), index into ``elements``
    elements: list[dict[str, Any]] = field(default_factory=list)  # id, global_id, class, name

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "schema": self.schema,
            "positions": self.positions.astype(np.float32).tobytes(),
            "normals": self.normals.astype(np.float32).tobytes(),
            "colors": self.colors.astype(np.float32).tobytes(),
            "indices": self.indices.astype(np.uint32).tobytes(),
            "transparent_from": self.transparent_from,
            "triangle_element": self.triangle_element.astype(np.uint32).tobytes(),
            "elements": self.elements,
        }


def _color(material: Any, ifc_class: str) -> tuple[tuple[float, float, float], bool]:
    """Colour and transparency of a face from its IFC style (or a class colour)."""
    transparent = ifc_class in TRANSPARENT_CLASSES
    if material is None or str(material.name).startswith("Ifc"):  # no own style
        return CLASS_COLORS.get(ifc_class, DEFAULT_COLOR), transparent
    d = material.diffuse
    alpha = material.transparency
    if not math.isnan(alpha) and alpha > 0.05:
        transparent = True
    return (float(d.r()), float(d.g()), float(d.b())), transparent


def tessellate(file: ifcopenshell.file, progress: Progress | None = None) -> ModelMesh:
    """All visible elements of a model as one triangle buffer (world coordinates, metres).

    Speed: shapes are computed in their LOCAL coordinates, so IfcOpenShell
    computes a shape that many elements share (types, mapped items: windows,
    doors, columns, ...) only once. Placing each element is a small numpy
    matrix product. On a test model this was 9x faster than world coordinates.
    The geometry kernel is chosen per element (fast CGAL, OpenCascade where
    needed), see shapes.py.

    ``progress(done, total)`` is called now and then with the number of elements.
    """
    hidden = [e for cls in HIDDEN_CLASSES for e in file.by_type(cls)]
    wanted = candidates(file, hidden)
    parts: dict[bool, list[tuple[np.ndarray, ...]]] = {False: [], True: []}
    elements: list[dict[str, Any]] = []
    shapes: dict[tuple[str, str, str], list[tuple[bool, np.ndarray, ...]]] = {}  # shared shapes
    reported = time.monotonic()
    for count, (kernel, shape) in enumerate(iter_shapes(file, hidden, wanted), start=1):
        try:
            _add_shape(file, kernel, shape, elements, parts, shapes)
        except Exception:  # one odd element must not hide the whole model
            logger.warning("Could not show element #%s", shape.id, exc_info=True)
        if progress is not None and time.monotonic() - reported > PROGRESS_INTERVAL_S:
            progress(min(count, len(wanted)), len(wanted))
            reported = time.monotonic()

    positions, normals, colors, indices, owners = [], [], [], [], []
    offset = 0
    counts = {}
    for transparent in (False, True):
        counts[transparent] = 0
        for verts, norms, cols, faces, owner in parts[transparent]:
            positions.append(verts)
            normals.append(norms)
            colors.append(cols)
            indices.append(faces + offset)
            owners.append(np.full(len(faces), owner, dtype=np.uint32))
            offset += len(verts)
            counts[transparent] += len(faces)
    empty3 = np.zeros((0, 3), dtype=np.float32)
    return ModelMesh(
        key=model_key(file),
        schema=file.schema,
        positions=np.concatenate(positions) if positions else empty3,
        normals=np.concatenate(normals) if normals else empty3,
        colors=np.concatenate(colors) if colors else empty3,
        indices=np.concatenate(indices) if indices else np.zeros((0, 3), dtype=np.uint32),
        transparent_from=counts[False],
        triangle_element=np.concatenate(owners) if owners else np.zeros(0, dtype=np.uint32),
        elements=elements,
    )


def _local_parts(shape: Any, ifc_class: str) -> list[tuple[bool, np.ndarray, ...]]:
    """A shape split by transparency, in local coordinates: (transparent, verts, normals,
    colours, faces) per part. Each part has its own vertices, so colours don't mix."""
    geometry = shape.geometry
    verts = np.asarray(geometry.verts, dtype=np.float32).reshape(-1, 3)
    faces = np.asarray(geometry.faces, dtype=np.uint32).reshape(-1, 3)
    if len(faces) == 0:
        return []
    normals = np.asarray(geometry.normals, dtype=np.float32).reshape(-1, 3)
    if len(normals) != len(verts):
        normals = np.zeros_like(verts)
    materials = list(geometry.materials) or [None]
    material_ids = np.asarray(geometry.material_ids, dtype=int)
    if len(material_ids) != len(faces) or material_ids.max(initial=0) >= len(materials):
        material_ids = np.zeros(len(faces), dtype=int)
    styles = [_color(m, ifc_class) for m in materials]
    result = []
    for transparent in (False, True):
        chosen = [i for i, (_, t) in enumerate(styles) if t == transparent]
        mask = np.isin(material_ids, chosen)
        if not mask.any():
            continue
        used, inverse = np.unique(faces[mask], return_inverse=True)
        cols = np.empty((len(used), 3), dtype=np.float32)
        face_colors = np.array([styles[i][0] for i in material_ids[mask]], dtype=np.float32)
        cols[inverse.reshape(-1)] = np.repeat(face_colors, 3, axis=0)
        result.append(
            (
                transparent,
                verts[used],
                normals[used],
                cols,
                inverse.reshape(-1, 3).astype(np.uint32),
            )
        )
    return result


def _add_shape(
    file: ifcopenshell.file,
    kernel: str,
    shape: Any,
    elements: list[dict[str, Any]],
    parts: dict[bool, list[tuple[np.ndarray, ...]]],
    shapes: dict[tuple[str, str, str], list[tuple[bool, np.ndarray, ...]]],
) -> None:
    element = file.by_id(shape.id)
    ifc_class = element.is_a()
    # the same shape is computed once; per kernel, as a shape may be redone with another one
    key = (kernel, str(shape.geometry.id), ifc_class)
    local = shapes.get(key)
    if local is None:
        local = shapes[key] = _local_parts(shape, ifc_class)
    if not local:
        return
    # 4 x 4 placement in metres; IfcOpenShell gives it column by column
    matrix = np.array(shape.transformation.matrix, dtype=np.float64).reshape(4, 4).T
    rotation, offset = matrix[:3, :3], matrix[:3, 3]
    owner = len(elements)
    elements.append(
        {
            "id": shape.id,
            "global_id": getattr(element, "GlobalId", None),
            "ifc_class": ifc_class,
            "name": getattr(element, "Name", None),
        }
    )
    for transparent, verts, normals, cols, faces in local:
        world = (verts @ rotation.T + offset).astype(np.float32)
        turned = (normals @ rotation.T).astype(np.float32)
        parts[transparent].append((world, turned, cols, faces, owner))


# --- What a run produced -------------------------------------------------------------------


@dataclass
class NodeOutputs:
    """The things of one node's outputs the 3D view can show."""

    files: list[ifcopenshell.file] = field(default_factory=list)
    meshes: list[Mesh] = field(default_factory=list)
    vectors: list[Vector] = field(default_factory=list)


def collect(value: Any, found: NodeOutputs, depth: int = 0) -> None:
    """Find models, shapes and vectors in an output value (nested lists too).

    Called right after a node ran (like serialize.to_json), never later:
    elements deleted by a later node must not be touched.
    """
    if isinstance(value, ifcopenshell.file):
        if not any(f is value for f in found.files):
            found.files.append(value)
    elif isinstance(value, ifcopenshell.entity_instance):
        # an element output shows its model (e.g. "Select Elements")
        try:
            collect(value.file, found, depth)
        except Exception:  # entity without a file (e.g. a scratch shape)
            pass
    elif isinstance(value, Mesh):
        found.meshes.append(value)
    elif isinstance(value, Vector):
        found.vectors.append(value)
    elif isinstance(value, list | tuple | dict) and depth < 6:
        items = value.values() if isinstance(value, dict) else value
        for item in list(items)[:5000]:
            collect(item, found, depth + 1)


class SceneCache:
    """Keeps tessellated models between runs while the same model object is in use."""

    def __init__(self) -> None:
        # key -> (model object, element count, mesh); the reference keeps id() unique
        self._models: dict[str, tuple[ifcopenshell.file, int, ModelMesh]] = {}

    def model(self, file: ifcopenshell.file, progress: Progress | None = None) -> ModelMesh:
        key = model_key(file)
        count = len(file.by_type("IfcProduct"))
        cached = self._models.get(key)
        if cached and cached[0] is file and cached[1] == count:
            return cached[2]
        mesh = tessellate(file, progress)
        self._models[key] = (file, count, mesh)
        return mesh

    def forget_except(self, keys: set[str]) -> None:
        for key in list(self._models):
            if key not in keys:
                del self._models[key]


def final_models(
    outputs: dict[str, NodeOutputs], model_inputs: dict[str, list[str]]
) -> list[ifcopenshell.file]:
    """The models to show: all models of the run, minus replaced versions.

    ``model_inputs`` maps each node to the nodes whose model it received. A
    model is "replaced" when a node got it and handed on a DIFFERENT model
    (e.g. Change Schema, Convert Length Unit, Merge Models with "others").
    """
    replaced: set[int] = set()
    for node_id, sources in model_inputs.items():
        produced = outputs.get(node_id, NodeOutputs()).files
        if not produced:
            continue
        for source in sources:
            for file in outputs.get(source, NodeOutputs()).files:
                if not any(file is p for p in produced):
                    replaced.add(id(file))
    seen: dict[int, ifcopenshell.file] = {}
    for found in outputs.values():
        for file in found.files:
            if id(file) not in replaced:
                seen.setdefault(id(file), file)
    return list(seen.values())


def preview_mesh(mesh: Mesh) -> dict[str, Any]:
    return {
        "positions": mesh.vertices.astype(np.float32).tobytes(),
        "indices": mesh.faces.astype(np.uint32).tobytes(),
        "color": mesh.color,
    }


__all__ = [
    "ModelMesh",
    "NodeOutputs",
    "SceneCache",
    "collect",
    "final_models",
    "model_key",
    "preview_mesh",
    "tessellate",
]
