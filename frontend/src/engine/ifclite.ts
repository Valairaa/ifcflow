// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The triangles of the 3D view, computed with IFClite (Rust -> WebAssembly).
//
// Why? IfcOpenShell's geometry (OpenCascade) is exact but slow in the browser:
// a 132 MB coordination model (6 800 mesh elements) takes minutes there,
// IFClite needs about 3 seconds. The 3D view only SHOWS the model; every
// calculation of the nodes (quantities, geometry nodes, checks) still runs
// with IfcOpenShell in Python. The exact IfcOpenShell view stays available
// (and is used when IFClite can't be loaded), see web.scene in Python.
//
// Runs inside the Python web worker (pyodide.worker.ts): the IFC text comes
// from Python, the buffers go to the editor in the same format as Python's
// own (scene.ModelMesh), so the viewer doesn't care which way was used.
import type { IfcAPI as IfcApiType } from "@ifc-lite/wasm/core";
import type { SceneElement } from "../types";

type Lite = { api: IfcApiType };
let lite: Promise<Lite> | null = null;

/** Load IFClite once (a separate chunk, only when the 3D view is used). */
function loadLite(): Promise<Lite> {
  lite ??= (async () => {
    const module = await import("@ifc-lite/wasm/core");
    await module.default(); // fetches and compiles the .wasm next to the module
    return { api: new module.IfcAPI() };
  })();
  return lite;
}

// Classes shown see-through, like scene.TRANSPARENT_CLASSES in Python.
const TRANSPARENT_CLASSES = new Set(["IFCWINDOW", "IFCPLATE", "IFCCURTAINWALL"]);
const BATCH = 500; // geometry jobs per call: progress in between

export interface LiteModel {
  positions: Uint8Array;
  normals: Uint8Array;
  colors: Uint8Array;
  indices: Uint8Array;
  transparent_from: number;
  triangle_element: Uint8Array;
}

/**
 * Triangles of a model in the 3D view's format: metres, Z up, minus `origin`.
 *
 * `elements` (from Python) are the elements to show; their order is what
 * `triangle_element` points into. Meshes of other elements (spaces,
 * openings) are left out, like in Python.
 */
export async function liteMesh(
  source: Uint8Array,
  elements: SceneElement[],
  origin: number[],
  progress: (done: number, total: number) => void,
): Promise<LiteModel> {
  const { api } = await loadLite();
  const index = new Map(elements.map((e, i) => [e.id, i]));
  const pre = api.buildPrePassOnce(source);
  try {
    const rtc: number[] = pre.needsShift && pre.rtcOffset ? Array.from(pre.rtcOffset) : [0, 0, 0];
    // IFClite: Y up, positions relative to a per-mesh origin, the model shifted by rtc.
    // IFC (and this view): Z up. x = x, y = -z, z = y.
    const shift = [rtc[0] - origin[0], rtc[1] - origin[1], rtc[2] - origin[2]];
    const parts: Record<"opaque" | "glass", Part[]> = { opaque: [], glass: [] };
    const total: number = pre.totalJobs;
    for (let start = 0; start < total; start += BATCH) {
      const end = Math.min(start + BATCH, total);
      const batch = api.processGeometryBatch(
        source,
        pre.jobs.slice(start * 3, end * 3),
        pre.unitScale,
        rtc[0],
        rtc[1],
        rtc[2],
        pre.needsShift,
        pre.voidKeys,
        pre.voidCounts,
        pre.voidValues,
        pre.styleIds,
        pre.styleColors,
      );
      try {
        for (let i = 0; i < batch.length; i++) {
          const mesh = batch.get(i);
          if (!mesh) continue;
          try {
            const owner = index.get(mesh.expressId);
            if (owner === undefined || mesh.indices.length === 0) continue;
            const color = mesh.color; // r, g, b, a (0..1)
            const glass = color[3] < 0.95 || TRANSPARENT_CLASSES.has(mesh.ifcType.toUpperCase());
            parts[glass ? "glass" : "opaque"].push(
              toPart(mesh.positions, mesh.normals, mesh.indices, mesh.origin, shift, color, owner),
            );
          } finally {
            mesh.free();
          }
        }
      } finally {
        batch.free();
      }
      progress(end, total);
    }
    return join(parts.opaque, parts.glass);
  } finally {
    api.clearPrePassCache();
  }
}

interface Part {
  positions: Float32Array;
  normals: Float32Array;
  color: [number, number, number];
  indices: Uint32Array;
  owner: number;
}

function toPart(
  positions: Float32Array,
  normals: Float32Array,
  indices: Uint32Array,
  meshOrigin: Float64Array,
  shift: number[],
  color: Float32Array,
  owner: number,
): Part {
  const out = new Float32Array(positions.length);
  const turned = new Float32Array(normals.length);
  // world (IFC) = YtoZ(meshOrigin + p) + rtc; the view gets world - origin (in float64 first)
  const ox = meshOrigin[0] + shift[0];
  const oy = -meshOrigin[2] + shift[1];
  const oz = meshOrigin[1] + shift[2];
  for (let i = 0; i < positions.length; i += 3) {
    out[i] = ox + positions[i];
    out[i + 1] = oy - positions[i + 2];
    out[i + 2] = oz + positions[i + 1];
  }
  for (let i = 0; i + 2 < normals.length; i += 3) {
    turned[i] = normals[i];
    turned[i + 1] = -normals[i + 2];
    turned[i + 2] = normals[i + 1];
  }
  return { positions: out, normals: turned, color: [color[0], color[1], color[2]], indices, owner };
}

/** One buffer per kind; the opaque triangles first (the view draws them in two groups). */
function join(opaque: Part[], glass: Part[]): LiteModel {
  const all = [...opaque, ...glass];
  const vertices = all.reduce((n, p) => n + p.positions.length / 3, 0);
  const triangles = all.reduce((n, p) => n + p.indices.length / 3, 0);
  const positions = new Float32Array(vertices * 3);
  const normals = new Float32Array(vertices * 3);
  const colors = new Float32Array(vertices * 3);
  const indices = new Uint32Array(triangles * 3);
  const owners = new Uint32Array(triangles);
  let v = 0;
  let t = 0;
  for (const part of all) {
    const count = part.positions.length / 3;
    positions.set(part.positions, v * 3);
    if (part.normals.length === part.positions.length) normals.set(part.normals, v * 3);
    for (let i = 0; i < count; i++) colors.set(part.color, (v + i) * 3);
    for (let i = 0; i < part.indices.length; i++) indices[t * 3 + i] = part.indices[i] + v;
    owners.fill(part.owner, t, t + part.indices.length / 3);
    v += count;
    t += part.indices.length / 3;
  }
  const opaqueTriangles = opaque.reduce((n, p) => n + p.indices.length / 3, 0);
  const bytes = (a: Float32Array | Uint32Array) => new Uint8Array(a.buffer);
  return {
    positions: bytes(positions),
    normals: bytes(normals),
    colors: bytes(colors),
    indices: bytes(indices),
    transparent_from: opaqueTriangles,
    triangle_element: bytes(owners),
  };
}
