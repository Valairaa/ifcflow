// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The triangles of the 3D view, computed with IFClite (Rust -> WebAssembly).
//
// Why? IfcOpenShell's geometry (OpenCascade) is exact but slow in the browser:
// a 132 MB coordination model (6 800 mesh elements) takes minutes there,
// IFClite needs about 2 seconds. The 3D view only SHOWS the model; every
// calculation of the nodes (quantities, geometry nodes, checks) still runs
// with IfcOpenShell in Python. The exact IfcOpenShell view stays available
// (and is used when IFClite can't be loaded), see web.scene in Python.
//
// Two steps, so the slow one runs only once per file and early:
//   prepare()  IFC bytes -> triangles in world coordinates (float64), per element
//   meshFor()  -> the view's buffers for an origin and Python's element table (fast)
// Runs in its own worker (ifclite.worker.ts), in parallel to Python.
import type { IfcAPI as IfcApiType } from "@ifc-lite/wasm/core";
import type { SceneElement } from "../types";

let lite: Promise<IfcApiType> | null = null;

/** Load IFClite once (a separate chunk). */
function loadLite(): Promise<IfcApiType> {
  lite ??= (async () => {
    const module = await import("@ifc-lite/wasm/core");
    await module.default(); // fetches and compiles the .wasm next to the module
    return new module.IfcAPI();
  })();
  return lite;
}

// Not shown, like scene.HIDDEN_CLASSES in Python (they would hide everything else).
const HIDDEN = new Set(["IFCSPACE", "IFCOPENINGELEMENT", "IFCOPENINGSTANDARDCASE"]);
// Shown see-through, like scene.TRANSPARENT_CLASSES in Python.
const TRANSPARENT_CLASSES = new Set(["IFCWINDOW", "IFCPLATE", "IFCCURTAINWALL"]);
const BATCH = 500; // geometry jobs per call: progress in between

/** A model's triangles in world coordinates (metres, Z up), ready for any origin. */
export interface Prepared {
  positions: Float64Array; // x, y, z per corner
  normals: Float32Array;
  colors: Float32Array;
  indices: Uint32Array; // opaque triangles first
  opaqueTriangles: number;
  owners: Uint32Array; // per triangle: express id of its element
  elements: { id: number; ifcClass: string }[]; // in order of appearance
  /** A point near the model: whole metres, z = 0 (see scene.model_origin in Python). */
  origin: number[];
  /** Per element (rooms too): its footprint [minX, minY, maxX, maxY] in world coordinates. */
  boxes: Map<number, number[]>;
}

/** The triangles of a part of the model, before the whole is done (no boxes yet). */
type PreparedPart = Omit<Prepared, "boxes">;

/**
 * Triangles of a model's IFC text (the slow step: about 2 s for 130 MB).
 * `onChunk` gets the view's buffers of each batch as soon as it is done, so the
 * model can build up on screen instead of appearing only at the end.
 */
export async function prepare(
  source: Uint8Array,
  progress: (done: number, total: number) => void = () => undefined,
  onChunk?: (chunk: LiteModel, origin: number[]) => void,
): Promise<Prepared> {
  const api = await loadLite();
  const pre = api.buildPrePassOnce(source);
  try {
    const rtc: number[] = pre.needsShift && pre.rtcOffset ? Array.from(pre.rtcOffset) : [0, 0, 0];
    const origin =
      Math.max(Math.abs(rtc[0]), Math.abs(rtc[1])) < 1000
        ? [0, 0, 0]
        : [Math.round(rtc[0]), Math.round(rtc[1]), 0];
    const all: Batch = { opaque: [], glass: [], classes: new Map() };
    const boxes = new Map<number, number[]>();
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
      const done: Batch = { opaque: [], glass: [], classes: new Map() };
      try {
        for (let i = 0; i < batch.length; i++) {
          const mesh = batch.get(i);
          if (!mesh) continue;
          try {
            const ifcClass = mesh.ifcType;
            if (mesh.indices.length > 0) grow(boxes, mesh.expressId, mesh, rtc); // rooms too
            if (HIDDEN.has(ifcClass.toUpperCase()) || mesh.indices.length === 0) continue;
            done.classes.set(mesh.expressId, ifcClass);
            const color = mesh.color; // r, g, b, a (0..1)
            const glass = color[3] < 0.95 || TRANSPARENT_CLASSES.has(ifcClass.toUpperCase());
            done[glass ? "glass" : "opaque"].push(toPart(mesh, rtc, color));
          } finally {
            mesh.free();
          }
        }
      } finally {
        batch.free();
      }
      all.opaque.push(...done.opaque);
      all.glass.push(...done.glass);
      for (const [id, ifcClass] of done.classes)
        if (!all.classes.has(id)) all.classes.set(id, ifcClass);
      if (onChunk && done.opaque.length + done.glass.length > 0)
        onChunk(meshFor(assemble(done, origin), origin), origin);
      progress(end, total);
    }
    return { ...assemble(all, origin), boxes };
  } finally {
    api.clearPrePassCache();
  }
}

/** Meshes of some elements, by kind, and the class of each element. */
interface Batch {
  opaque: Part[];
  glass: Part[];
  classes: Map<number, string>;
}

function assemble(batch: Batch, origin: number[]): PreparedPart {
  return {
    ...join(batch.opaque, batch.glass),
    elements: [...batch.classes].map(([id, ifcClass]) => ({ id, ifcClass })),
    origin,
  };
}

/** The view's buffers (SceneModel fields): float32, minus `origin`, owners as element indices. */
export interface LiteModel {
  positions: Uint8Array;
  normals: Uint8Array;
  colors: Uint8Array;
  indices: Uint8Array;
  transparent_from: number;
  triangle_element: Uint8Array;
  elements: SceneElement[];
}

/**
 * Buffers for the 3D view. `table`: Python's element table (ids, GlobalIds,
 * names); triangles of elements not in it are left out. Without a table
 * (the model shown before Python has opened it) the elements come from IFClite.
 */
export function meshFor(model: PreparedPart, origin: number[], table?: SceneElement[]): LiteModel {
  const elements: SceneElement[] =
    table ??
    model.elements.map((e) => ({ id: e.id, ifc_class: e.ifcClass, global_id: null, name: null }));
  const index = new Map(elements.map((e, i) => [e.id, i]));
  const triangles = model.owners.length;
  const keep = new Uint8Array(triangles);
  let kept = 0;
  let keptOpaque = 0;
  for (let t = 0; t < triangles; t++) {
    if (index.has(model.owners[t])) {
      keep[t] = 1;
      kept++;
      if (t < model.opaqueTriangles) keptOpaque++;
    }
  }
  const indices = new Uint32Array(kept * 3);
  const owners = new Uint32Array(kept);
  for (let t = 0, k = 0; t < triangles; t++) {
    if (!keep[t]) continue;
    indices[k * 3] = model.indices[t * 3];
    indices[k * 3 + 1] = model.indices[t * 3 + 1];
    indices[k * 3 + 2] = model.indices[t * 3 + 2];
    owners[k++] = index.get(model.owners[t])!;
  }
  const positions = new Float32Array(model.positions.length);
  for (let i = 0; i < positions.length; i += 3) {
    positions[i] = model.positions[i] - origin[0]; // in float64, then float32: stays exact
    positions[i + 1] = model.positions[i + 1] - origin[1];
    positions[i + 2] = model.positions[i + 2] - origin[2];
  }
  const bytes = (a: Float32Array | Uint32Array) => new Uint8Array(a.buffer);
  return {
    positions: bytes(positions),
    normals: bytes(model.normals.slice()),
    colors: bytes(model.colors.slice()),
    indices: bytes(indices),
    transparent_from: keptOpaque,
    triangle_element: bytes(owners),
    elements,
  };
}

interface Part {
  positions: Float64Array;
  normals: Float32Array;
  color: [number, number, number];
  indices: Uint32Array;
  owner: number;
}

/** IFClite: Y up, positions relative to a per-mesh origin, the model shifted by rtc. */
function toPart(
  mesh: {
    positions: Float32Array;
    normals: Float32Array;
    indices: Uint32Array;
    origin: Float64Array;
    expressId: number;
  },
  rtc: number[],
  color: Float32Array,
): Part {
  const p = mesh.positions;
  const n = mesh.normals;
  const o = mesh.origin;
  const world = new Float64Array(p.length);
  const turned = new Float32Array(n.length);
  // IFC (and this view): Z up. world = (x, -z, y) of (origin + p), plus rtc
  for (let i = 0; i < p.length; i += 3) {
    world[i] = o[0] + p[i] + rtc[0];
    world[i + 1] = -(o[2] + p[i + 2]) + rtc[1];
    world[i + 2] = o[1] + p[i + 1] + rtc[2];
  }
  for (let i = 0; i + 2 < n.length; i += 3) {
    turned[i] = n[i];
    turned[i + 1] = -n[i + 2];
    turned[i + 2] = n[i + 1];
  }
  return {
    positions: world,
    normals: turned,
    color: [color[0], color[1], color[2]],
    indices: mesh.indices,
    owner: mesh.expressId,
  };
}

/** One buffer per kind; the opaque triangles first (the view draws them in two groups). */
function join(opaque: Part[], glass: Part[]) {
  const all = [...opaque, ...glass];
  const vertices = all.reduce((sum, part) => sum + part.positions.length / 3, 0);
  const triangles = all.reduce((sum, part) => sum + part.indices.length / 3, 0);
  const positions = new Float64Array(vertices * 3);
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
  const opaqueTriangles = opaque.reduce((sum, part) => sum + part.indices.length / 3, 0);
  return { positions, normals, colors, indices, opaqueTriangles, owners };
}

/** Widen an element's footprint by a mesh (IFClite's axes turned like in toPart). */
function grow(
  boxes: Map<number, number[]>,
  id: number,
  mesh: { positions: Float32Array; origin: Float64Array },
  rtc: number[],
) {
  const box = boxes.get(id) ?? [Infinity, Infinity, -Infinity, -Infinity];
  const p = mesh.positions;
  const o = mesh.origin;
  for (let i = 0; i < p.length; i += 3) {
    const x = o[0] + p[i] + rtc[0];
    const y = -(o[2] + p[i + 2]) + rtc[1];
    box[0] = Math.min(box[0], x);
    box[1] = Math.min(box[1], y);
    box[2] = Math.max(box[2], x);
    box[3] = Math.max(box[3], y);
  }
  boxes.set(id, box);
}

/**
 * A sample for building and testing nodes on big models: the `count` elements
 * nearest to a random one, measured as a square around it (a column through
 * all storeys, so every storey and most kinds of elements are in it).
 */
export function sampleIds(
  boxes: Map<number, number[]>,
  count: number,
  random: () => number = Math.random,
): number[] {
  const centers = [...boxes].map(([id, b]) => ({ id, x: (b[0] + b[2]) / 2, y: (b[1] + b[3]) / 2 }));
  if (centers.length === 0) return [];
  const middle = centers[Math.floor(random() * centers.length)];
  const away = (c: { x: number; y: number }) =>
    Math.max(Math.abs(c.x - middle.x), Math.abs(c.y - middle.y));
  return centers
    .sort((a, b) => away(a) - away(b))
    .slice(0, count)
    .map((c) => c.id);
}
