// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Web worker for the 3D triangles (IFClite), separate from the Python worker:
// when an IFC file is uploaded, its triangles are computed HERE while Python
// opens the same file for the nodes (13 s for 130 MB). The 3D view can show
// the model after about 3 s, and when Python's scene arrives it only names
// the file, whose triangles are ready (see ifclite.ts, web.scene in Python).
import { meshFor, prepare, sampleIds, type LiteModel, type Prepared } from "./ifclite";
import type { SceneElement } from "../types";

export type LiteRequest =
  | { id: number; type: "prepare"; name: string; data: Uint8Array }
  | { id: number; type: "mesh"; name: string; origin: number[]; table?: SceneElement[] }
  | { id: number; type: "meshBytes"; data: Uint8Array; origin: number[]; table: SceneElement[] }
  | { id: number; type: "sample"; name: string; count: number };

export type LiteResponse =
  | { id: number; ok: true; result: unknown }
  | { id: number; ok: false; error: string }
  | { type: "progress"; done: number; total: number }
  | { type: "chunk"; name: string; model: LiteModel; origin: number[] };

const MAX_FILES = 3; // prepared models kept (memory: about 60 MB per 1 M triangles)
const prepared = new Map<string, Promise<Prepared>>();

const progress = (done: number, total: number) =>
  postMessage({ type: "progress", done, total } satisfies LiteResponse);

async function handle(request: LiteRequest): Promise<unknown> {
  switch (request.type) {
    case "prepare": {
      prepared.delete(request.name); // a new upload with the same name replaces it
      const name = request.name;
      const job = prepare(request.data, progress, (model, origin) =>
        postMessage({ type: "chunk", name, model, origin } satisfies LiteResponse, {
          transfer: buffersOf(model),
        }),
      );
      prepared.set(request.name, job);
      while (prepared.size > MAX_FILES) prepared.delete(prepared.keys().next().value!);
      job.catch(() => prepared.get(request.name) === job && prepared.delete(request.name));
      const model = await job;
      return { origin: model.origin, triangles: model.owners.length };
    }
    case "mesh": {
      const job = prepared.get(request.name);
      if (!job) return null; // not here (e.g. uploaded before this page was opened)
      return meshFor(await job, request.origin, request.table);
    }
    case "sample": {
      const job = prepared.get(request.name);
      return job ? sampleIds((await job).boxes, request.count) : null;
    }
    case "meshBytes":
      return meshFor(await prepare(request.data, progress), request.origin, request.table);
  }
}

self.onmessage = async (event: MessageEvent<LiteRequest>) => {
  const request = event.data;
  try {
    const result = await handle(request);
    const transfer = result && typeof result === "object" ? buffersOf(result as LiteModel) : [];
    postMessage({ id: request.id, ok: true, result } satisfies LiteResponse, { transfer });
  } catch (err) {
    const error = err instanceof Error ? err.message : String(err);
    postMessage({ id: request.id, ok: false, error } satisfies LiteResponse);
  }
};

function buffersOf(model: Partial<LiteModel>): ArrayBuffer[] {
  const arrays = [model.positions, model.normals, model.colors, model.indices];
  return [...arrays, model.triangle_element]
    .filter((a): a is Uint8Array => a instanceof Uint8Array)
    .map((a) => a.buffer as ArrayBuffer);
}
