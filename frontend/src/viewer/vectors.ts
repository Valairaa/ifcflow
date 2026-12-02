// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Vectors of the selected nodes as arrows in the 3D view (like Grasshopper's
// preview). Outputs that are points (origin, center(s), minimum, maximum, ...)
// are drawn as dots and used as the start of the arrows:
//
//   Surface Normals: normals + centers (same count) -> one arrow per face
//   Element Axes:    origin + x / y / z axis        -> three arrows at the element
//   Vector XYZ:      vector                         -> an arrow from (0, 0, 0)
import type { NodeResultJson, NodeSpec } from "../types";

export type XYZ = [number, number, number];
export interface VectorPreview {
  arrows: { from: XYZ; direction: XYZ }[];
  points: XYZ[];
}

const POINT_OUTPUTS = /^(origin|center|centers|centre|minimum|maximum|points?|start|end)$/i;

function vectorsIn(value: unknown, found: XYZ[] = [], depth = 0): XYZ[] {
  if (depth > 6 || !value || typeof value !== "object") return found;
  if (Array.isArray(value)) {
    for (const item of value) vectorsIn(item, found, depth + 1);
  } else {
    const v = value as { kind?: string; x?: number; y?: number; z?: number };
    if (v.kind === "vector") found.push([Number(v.x), Number(v.y), Number(v.z)]);
  }
  return found;
}

/**
 * Arrows and dots for the vector outputs of the given nodes. Positions are
 * shifted by the scene's `origin` (see SceneData.origin), like the models.
 */
export function vectorPreview(
  nodes: { spec: NodeSpec; result: NodeResultJson | undefined }[],
  origin: number[] = [0, 0, 0],
): VectorPreview {
  const preview: VectorPreview = { arrows: [], points: [] };
  for (const { spec, result } of nodes) {
    if (!result || result.status !== "ok") continue;
    const outputs = spec.outputs.filter((p) => p.type === "vector");
    const anchors =
      outputs
        .filter((p) => POINT_OUTPUTS.test(p.name))
        .map((p) => vectorsIn(result.outputs[p.name]))
        .find((list) => list.length > 0) ?? [];
    for (const port of outputs) {
      const vectors = vectorsIn(result.outputs[port.name]);
      if (POINT_OUTPUTS.test(port.name)) {
        preview.points.push(...vectors);
        continue;
      }
      vectors.forEach((direction, i) => {
        const from: XYZ =
          anchors.length === vectors.length
            ? anchors[i]
            : anchors.length === 1
              ? anchors[0]
              : [0, 0, 0];
        preview.arrows.push({ from, direction });
      });
    }
  }
  // keep the view fast and readable
  preview.arrows = preview.arrows.slice(0, 2000);
  preview.points = preview.points.slice(0, 5000);
  const shift = (p: XYZ): XYZ => [p[0] - origin[0], p[1] - origin[1], p[2] - origin[2]];
  preview.points = preview.points.map(shift);
  preview.arrows = preview.arrows.map((a) => ({ ...a, from: shift(a.from) }));
  return preview;
}
