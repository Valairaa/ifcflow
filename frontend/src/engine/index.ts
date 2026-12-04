// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The editor talks to the Python engine only through `EngineClient`.
// Two implementations:
//
//   BrowserEngine (default)  Python runs in the user's browser (Pyodide).
//                            No server work at all -> free hosting, data stays local.
//   HttpEngine               Python runs in `ifcwizard serve` on this computer.
//                            Useful for development: open the editor with ?engine=server
import type {
  ElementInfo,
  GraphJson,
  NodeResultJson,
  NodeSpec,
  SceneData,
  SceneElement,
  SceneModel,
} from "../types";
import type { LiteModel } from "./ifclite";
import type { LiteRequest, LiteResponse } from "./ifclite.worker";
import type { WorkerRequest, WorkerResponse } from "./pyodide.worker";

export interface WorkspaceFile {
  name: string;
  size: number;
}

export type SceneProgress = (done: number, total: number) => void;

export interface EngineClient {
  listNodes(): Promise<NodeSpec[]>;
  /**
   * The node library before the engine is ready (built with the editor), so nodes
   * can be shown and placed right away; null when there is none. Runs wait for the engine.
   */
  nodeMask?(): Promise<NodeSpec[] | null>;
  /** viewNode: the 3D view shows the models as they are right after this node. */
  run(graph: GraphJson, viewNode?: string | null): Promise<Record<string, NodeResultJson>>;
  writeFile(name: string, data: Uint8Array): Promise<void>;
  readFile(name: string): Promise<Uint8Array>;
  deleteFile(name: string): Promise<void>;
  listFiles(): Promise<WorkspaceFile[]>;
  /**
   * 3D view: the scene of the last run (only the browser engine has it).
   * onProgress(done, total) counts the elements while a model is computed.
   * exact: triangles from IfcOpenShell (slower) instead of IFClite.
   */
  scene?(known: string[], onProgress?: SceneProgress, exact?: boolean): Promise<SceneData>;
  /**
   * The model of an uploaded IFC file as soon as its triangles are ready, before
   * Python has opened it (null: not available). Without GlobalIds and names yet.
   */
  earlyScene?(fileName: string): Promise<SceneData | null>;
  /** Called while the triangles of an uploaded IFC file are computed, and when done (ok or not). */
  onModelReady?: (fileName: string, ok: boolean) => void;
  onModelProgress?: (fileName: string, done: number, total: number) => void;
  /** A part of an uploaded IFC file's model, as soon as it is computed (the model builds up). */
  onModelChunk?: (fileName: string, model: LiteModel, origin: number[]) => void;
  /** A run starts computing this node (the toolbar says which step is busy). */
  onNodeStarted?: (nodeId: string) => void;
  /** Python crashed (it is started again: onRestarted, the uploaded files are back). */
  onCrashed?: () => void;
  onRestarted?: () => void;
  elementInfo?(model: string, elementId: number): Promise<ElementInfo>;
  /**
   * A sample of an uploaded IFC file: about `count` elements around a random one
   * (see ifcwizard/sample.py), written as a new file to run the nodes on.
   */
  sample?(fileName: string, count: number): Promise<Sample>;
}

export interface Sample {
  path: string; // the sample's file in the workspace
  elements: number;
}

// --- Configuration -------------------------------------------------------------------
// Can be changed with URL parameters, e.g. when embedding into another website:
//   ?engine=server            use the local Python server instead of the browser
//   ?pyodide=/pyodide/        load Pyodide from your own site (self-hosting);
//                             only addresses on THIS site are accepted, see runtimeUrl()
//   ?scripts=off|on           Python Script nodes, see scriptsAllowed() below
export const PYODIDE_VERSION = "0.29.5"; // must match the ABI of the IfcOpenShell wheel
// Defaults; a self-hosting site sets its own at build time (VITE_PYODIDE_URL, ...).
const DEFAULT_PYODIDE_URL =
  import.meta.env.VITE_PYODIDE_URL ?? `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const DEFAULT_IFCOPENSHELL_WHEEL =
  import.meta.env.VITE_IFCOPENSHELL_WHEEL ??
  "https://ifcopenshell.github.io/wasm-wheels/ifcopenshell-0.8.5-cp313-cp313-pyodide_2025_0_wasm32.whl";

/**
 * A runtime address from the URL (?pyodide=, ?ifcopenshell=), but ONLY on this
 * site. Security: a link like ?pyodide=https://evil.example/ would otherwise
 * run someone else's code inside IFC Wizard, which could read the models the
 * user opens afterwards. Other sources can only be set when building.
 */
export function runtimeUrl(value: string | null, fallback: string): string {
  if (!value) return fallback;
  try {
    const url = new URL(value, window.location.href);
    return url.origin === window.location.origin ? url.href : fallback;
  } catch {
    return fallback;
  }
}

/**
 * May Python Script nodes run? (Security setting, see docs/SECURITY.md.)
 *
 *   built with VITE_IFCWIZARD_SCRIPTS=off  never (e.g. the bimvibe deployment);
 *                                        a link can NOT switch them on again
 *   ?scripts=off                         no
 *   embedded (?host=...)                 no, unless the host adds ?scripts=on
 *   otherwise (opened directly / local)  yes: the user's own computer
 *
 * The engine enforces this (the nodes are refused there), the menu only hides them.
 */
export function scriptsAllowed(
  params: URLSearchParams = new URLSearchParams(window.location.search),
): boolean {
  if (import.meta.env.VITE_IFCWIZARD_SCRIPTS === "off") return false;
  const value = params.get("scripts");
  if (value === "off") return false;
  if (params.has("host")) return value === "on";
  return true;
}

export function createEngine(onProgress: (text: string) => void): EngineClient {
  const params = new URLSearchParams(window.location.search);
  // Server mode: the server decides (`ifcwizard serve --no-scripts`).
  if (params.get("engine") === "server") return new HttpEngine();
  return new BrowserEngine(onProgress, {
    pyodideUrl: runtimeUrl(params.get("pyodide"), DEFAULT_PYODIDE_URL),
    ifcopenshellWheel: runtimeUrl(params.get("ifcopenshell"), DEFAULT_IFCOPENSHELL_WHEEL),
    allowScripts: scriptsAllowed(params),
  });
}

// --- Browser engine (Pyodide in a web worker) ------------------------------------------

// A worker request without its id (the id is added by `call`).
type DistributiveOmit<T, K extends PropertyKey> = T extends unknown ? Omit<T, K> : never;
type Request = DistributiveOmit<WorkerRequest, "id">;

/** Python could not go on; the editor starts a new one (see BrowserEngine.restartPython). */
export const PYTHON_CRASHED = "Python crashed";

export class BrowserEngine implements EngineClient {
  private worker!: Worker;
  private nextId = 1;
  private pending = new Map<
    number,
    { resolve: (v: unknown) => void; reject: (e: Error) => void }
  >();
  private ready!: Promise<NodeSpec[]>;
  // Uploaded files, to give them to a new Python after a crash (it starts empty).
  private uploads = new Map<string, Uint8Array>();
  private onProgress: (text: string) => void;
  private options: { pyodideUrl: string; ifcopenshellWheel: string; allowScripts: boolean };
  private sceneProgress: SceneProgress | undefined;
  // The 3D triangles (IFClite) in a second worker, in parallel to Python.
  private lite: Worker;
  private litePending = new Map<
    number,
    { resolve: (v: unknown) => void; reject: (e: Error) => void }
  >();
  private preparing: string | null = null; // file whose triangles are being computed
  private prepared = new Map<string, Promise<{ origin: number[] } | null>>();
  private origins = new Map<string, number[]>(); // per prepared file: the origin it is shown with
  onModelReady?: (fileName: string, ok: boolean) => void;
  onModelProgress?: (fileName: string, done: number, total: number) => void;
  onModelChunk?: (fileName: string, model: LiteModel, origin: number[]) => void;
  onNodeStarted?: (nodeId: string) => void;
  onCrashed?: () => void;
  onRestarted?: () => void;

  constructor(
    onProgress: (text: string) => void,
    options: { pyodideUrl: string; ifcopenshellWheel: string; allowScripts: boolean },
  ) {
    this.onProgress = onProgress;
    this.options = options;
    this.startPython();

    this.lite = new Worker(new URL("./ifclite.worker.ts", import.meta.url), { type: "module" });
    this.lite.onmessage = (event: MessageEvent<LiteResponse>) => {
      const msg = event.data;
      if ("type" in msg) {
        if (msg.type === "chunk") return this.onModelChunk?.(msg.name, msg.model, msg.origin);
        if (this.preparing) this.onModelProgress?.(this.preparing, msg.done, msg.total);
        this.sceneProgress?.(msg.done, msg.total);
        return;
      }
      const waiting = this.litePending.get(msg.id);
      this.litePending.delete(msg.id);
      if (msg.ok) waiting?.resolve(msg.result);
      else waiting?.reject(new Error(msg.error));
    };
  }

  /** A new Python worker; after a crash it gets the uploaded files again. */
  private startPython() {
    this.worker = new Worker(new URL("./pyodide.worker.ts", import.meta.url), { type: "module" });
    this.worker.onmessage = (event: MessageEvent<WorkerResponse>) => {
      const msg = event.data;
      if ("type" in msg) {
        if (msg.type === "progress") this.onProgress(msg.text);
        else if (msg.type === "nodeStarted") this.onNodeStarted?.(msg.node);
        else this.sceneProgress?.(msg.done, msg.total);
        return;
      }
      const waiting = this.pending.get(msg.id);
      this.pending.delete(msg.id);
      if (msg.ok) waiting?.resolve(msg.result);
      else waiting?.reject(new Error(msg.error));
      if (!msg.ok && msg.fatal) this.restartPython();
    };
    // The wheel of IFC Wizard itself is served next to the editor (public/wheels/).
    const baseUrl = new URL(import.meta.env.BASE_URL, window.location.href).href;
    this.ready = this.call({ type: "init", baseUrl, ...this.options }) as Promise<NodeSpec[]>;
    // the worker handles requests in order: the files arrive right after its start
    for (const [name, data] of this.uploads)
      void this.call({ type: "writeFile", name, data: data.slice() });
  }

  /** Python can't be used after a fatal error: drop it and start a new one. */
  private restartPython() {
    this.onCrashed?.();
    this.worker.terminate();
    for (const waiting of this.pending.values()) waiting.reject(new Error(PYTHON_CRASHED));
    this.pending.clear();
    this.startPython();
    void this.ready.then(() => this.onRestarted?.());
  }

  private callLite(request: DistributiveOmit<LiteRequest, "id">, transfer: Transferable[] = []) {
    const id = this.nextId++;
    return new Promise<unknown>((resolve, reject) => {
      this.litePending.set(id, { resolve, reject });
      this.lite.postMessage({ ...request, id }, transfer);
    });
  }

  /** Start computing the triangles of an IFC file (in parallel to Python opening it). */
  private prepare(name: string, data: Uint8Array) {
    const job = (async () => {
      this.preparing = name;
      try {
        return (await this.callLite({ type: "prepare", name, data }, [data.buffer])) as {
          origin: number[];
        };
      } catch (err) {
        console.warn(`IFClite could not read ${name}`, err);
        return null;
      } finally {
        if (this.preparing === name) this.preparing = null;
      }
    })();
    this.prepared.set(name, job);
    this.origins.delete(name);
    void job.then((ready) => {
      if (ready) this.origins.set(name, ready.origin);
      this.onModelReady?.(name, Boolean(ready));
    });
    return job;
  }

  async earlyScene(fileName: string): Promise<SceneData | null> {
    const ready = await this.prepared.get(fileName);
    if (!ready) return null;
    const mesh = (await this.callLite({
      type: "mesh",
      name: fileName,
      origin: ready.origin,
    })) as LiteModel | null;
    if (!mesh) return null;
    const key = `early:${fileName}`;
    return { models: [{ key, version: key, ...mesh }], previews: [], origin: ready.origin };
  }

  private call(request: Request, transfer: Transferable[] = []): Promise<unknown> {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.worker.postMessage({ ...request, id }, transfer);
    });
  }

  listNodes() {
    return this.ready;
  }

  async nodeMask() {
    try {
      const url = new URL(
        "wheels/nodes.json",
        new URL(import.meta.env.BASE_URL, window.location.href),
      );
      const response = await fetch(url);
      return response.ok ? ((await response.json()) as NodeSpec[]) : null;
    } catch {
      return null; // no mask: the editor waits for the engine
    }
  }

  async run(graph: GraphJson, viewNode: string | null = null) {
    await this.ready;
    const answer = (await this.call({
      type: "run",
      graph: JSON.stringify(graph),
      viewNode,
    })) as {
      results?: Record<string, NodeResultJson>;
      error?: string;
    };
    if (answer.error) throw new Error(answer.error);
    return answer.results ?? {};
  }

  async writeFile(name: string, data: Uint8Array) {
    // IFC: the 3D triangles are computed right away, while Python opens the model
    if (/\.ifc$/i.test(name)) void this.prepare(name, data.slice());
    this.uploads.set(name, data.slice());
    // No waiting for the engine: the worker handles requests in order, after its start.
    await this.call({ type: "writeFile", name, data }, [data.buffer]);
  }

  async readFile(name: string) {
    await this.ready;
    return (await this.call({ type: "readFile", name })) as Uint8Array;
  }

  async deleteFile(name: string) {
    await this.ready;
    this.uploads.delete(name);
    await this.call({ type: "deleteFile", name });
  }

  async listFiles() {
    await this.ready;
    return (await this.call({ type: "listFiles" })) as WorkspaceFile[];
  }

  async scene(known: string[], onProgress?: SceneProgress, exact = false) {
    await this.ready;
    this.sceneProgress = onProgress; // requests run one after another in the worker
    try {
      const fileOrigins = Object.fromEntries(this.origins);
      const ask = (sources: boolean) =>
        this.call({ type: "scene", known, sources, fileOrigins }) as Promise<SceneData>;
      if (exact) return await ask(false);
      const data = await ask(true);
      try {
        return await this.withTriangles(data);
      } catch (err) {
        console.warn("IFClite failed, computing the 3D view with IfcOpenShell", err);
        return {
          ...(await ask(false)),
          fallback: err instanceof Error ? err.message : String(err),
        };
      }
    } finally {
      if (this.sceneProgress === onProgress) this.sceneProgress = undefined;
    }
  }

  /** Ask the IFClite worker about a workspace file; its triangles are computed again if needed. */
  private async fromLite<T>(name: string, ask: () => Promise<T | null>): Promise<T> {
    const ready = (await this.prepared.get(name)) && (await ask());
    if (ready) return ready;
    await this.prepare(name, await this.readFile(name)); // e.g. uploaded long ago, dropped
    const again = await ask();
    if (!again) throw new Error(`IFClite could not read ${name}`);
    return again;
  }

  private fileMesh(name: string, origin: number[], table: SceneElement[]) {
    return this.fromLite(
      name,
      () => this.callLite({ type: "mesh", name, origin, table }) as Promise<LiteModel | null>,
    );
  }

  async sample(fileName: string, count: number) {
    const ids = await this.fromLite(
      fileName,
      () => this.callLite({ type: "sample", name: fileName, count }) as Promise<number[] | null>,
    );
    await this.ready;
    const ask = { type: "sample", path: fileName, ids: JSON.stringify(ids) } as const;
    const made = (await this.call(ask)) as Sample;
    this.prepared.delete(made.path); // the triangles of the last sample (same name, other ids)
    return made;
  }

  /** Python's models (file name or IFC text + element table) -> triangles from IFClite. */
  private async withTriangles(data: SceneData): Promise<SceneData> {
    type Source = SceneModel & { source_file?: string; source?: Uint8Array };
    const origin = data.origin ?? [0, 0, 0]; // Python chose it (see fileOrigins)
    for (const model of data.models as Source[]) {
      if (model.unchanged) continue;
      const table = model.elements ?? [];
      let mesh: LiteModel | null = null;
      if (model.source_file) {
        mesh = await this.fileMesh(model.source_file, origin, table);
      } else if (model.source) {
        const bytes = model.source;
        mesh = (await this.callLite({ type: "meshBytes", data: bytes, origin, table }, [
          bytes.buffer,
        ])) as LiteModel;
      }
      if (mesh) Object.assign(model, mesh);
      delete model.source;
      delete model.source_file;
    }
    return data;
  }

  async elementInfo(model: string, elementId: number) {
    await this.ready;
    return (await this.call({ type: "elementInfo", model, elementId })) as ElementInfo;
  }
}

// --- HTTP engine (local Python server, for development) ------------------------------------

export class HttpEngine implements EngineClient {
  constructor(private baseUrl = "") {}

  private async request(path: string, init?: RequestInit): Promise<Response> {
    const response = await fetch(`${this.baseUrl}${path}`, init);
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail ?? `Server error ${response.status}`);
    }
    return response;
  }

  async listNodes(): Promise<NodeSpec[]> {
    return (await this.request("/api/nodes")).json();
  }

  async run(graph: GraphJson): Promise<Record<string, NodeResultJson>> {
    const response = await this.request("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(graph),
    });
    return (await response.json()).results;
  }

  async writeFile(name: string, data: Uint8Array) {
    await this.request(`/api/files/${encodeURIComponent(name)}`, {
      method: "PUT",
      body: new Blob([new Uint8Array(data)]),
    });
  }

  async readFile(name: string) {
    const response = await this.request(`/api/files/${encodeURIComponent(name)}`);
    return new Uint8Array(await response.arrayBuffer());
  }

  async deleteFile(name: string) {
    await this.request(`/api/files/${encodeURIComponent(name)}`, { method: "DELETE" });
  }

  async listFiles(): Promise<WorkspaceFile[]> {
    return (await this.request("/api/files")).json();
  }
}
