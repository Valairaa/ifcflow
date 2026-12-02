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
import type { ElementInfo, GraphJson, NodeResultJson, NodeSpec, SceneData } from "../types";
import type { WorkerRequest, WorkerResponse } from "./pyodide.worker";

export interface WorkspaceFile {
  name: string;
  size: number;
}

export type SceneProgress = (done: number, total: number) => void;

export interface EngineClient {
  listNodes(): Promise<NodeSpec[]>;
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
  elementInfo?(model: string, elementId: number): Promise<ElementInfo>;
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

export class BrowserEngine implements EngineClient {
  private worker: Worker;
  private nextId = 1;
  private pending = new Map<
    number,
    { resolve: (v: unknown) => void; reject: (e: Error) => void }
  >();
  private ready: Promise<NodeSpec[]>;
  private sceneProgress: SceneProgress | undefined;

  constructor(
    onProgress: (text: string) => void,
    options: { pyodideUrl: string; ifcopenshellWheel: string; allowScripts: boolean },
  ) {
    this.worker = new Worker(new URL("./pyodide.worker.ts", import.meta.url), { type: "module" });
    this.worker.onmessage = (event: MessageEvent<WorkerResponse>) => {
      const msg = event.data;
      if ("type" in msg) {
        if (msg.type === "progress") onProgress(msg.text);
        else this.sceneProgress?.(msg.done, msg.total);
        return;
      }
      const waiting = this.pending.get(msg.id);
      this.pending.delete(msg.id);
      if (msg.ok) waiting?.resolve(msg.result);
      else waiting?.reject(new Error(msg.error));
    };
    // The wheel of IFC Wizard itself is served next to the editor (public/wheels/).
    const baseUrl = new URL(import.meta.env.BASE_URL, window.location.href).href;
    this.ready = this.call({ type: "init", baseUrl, ...options }) as Promise<NodeSpec[]>;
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
    await this.ready;
    await this.call({ type: "writeFile", name, data }, [data.buffer]);
  }

  async readFile(name: string) {
    await this.ready;
    return (await this.call({ type: "readFile", name })) as Uint8Array;
  }

  async deleteFile(name: string) {
    await this.ready;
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
      return (await this.call({ type: "scene", known, exact })) as SceneData;
    } finally {
      if (this.sceneProgress === onProgress) this.sceneProgress = undefined;
    }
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
