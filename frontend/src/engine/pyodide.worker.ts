// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Web worker that runs the Python engine in the browser with Pyodide.
//
// Why a worker? Python runs in a background thread, so the editor stays
// responsive while a big IFC model is processed.
//
// Everything runs on the user's computer. The host website (e.g. bimvibe)
// only serves static files. Pyodide and the IfcOpenShell WebAssembly build
// are downloaded once and then cached by the browser.
//
// Files: the worker keeps a small virtual folder "/workspace". Uploaded files
// (IFC, Excel, CSV, PDF, ...) are written there, and export nodes write their
// results there. The editor lists the files for download.
import type { PyodideInterface } from "pyodide";
import type { SceneData, SceneElement, SceneModel } from "../types";
import { liteMesh } from "./ifclite";

/** Messages from the editor to the worker. */
export type WorkerRequest =
  | {
      id: number;
      type: "init";
      baseUrl: string;
      pyodideUrl: string;
      ifcopenshellWheel: string;
      allowScripts: boolean;
    }
  | { id: number; type: "run"; graph: string; viewNode: string | null }
  | { id: number; type: "writeFile"; name: string; data: Uint8Array }
  | { id: number; type: "readFile"; name: string }
  | { id: number; type: "deleteFile"; name: string }
  | { id: number; type: "listFiles" }
  | { id: number; type: "scene"; known: string[]; exact: boolean }
  | { id: number; type: "elementInfo"; model: string; elementId: number };

/** Messages from the worker back to the editor. */
export type WorkerResponse =
  | { id: number; ok: true; result: unknown }
  | { id: number; ok: false; error: string }
  | { type: "progress"; text: string }
  | { type: "sceneProgress"; done: number; total: number };

const WORKSPACE = "/workspace";
let pyodide: PyodideInterface | null = null;

const progress = (text: string) => postMessage({ type: "progress", text } satisfies WorkerResponse);

/** Only plain file names are allowed (no folders, no "..") to keep the workspace tidy. */
function workspacePath(name: string): string {
  const clean = name.split(/[\\/]/).pop() ?? "";
  if (!clean || clean === "." || clean === "..") throw new Error(`Invalid file name: ${name}`);
  return `${WORKSPACE}/${clean}`;
}

async function init(
  baseUrl: string,
  pyodideUrl: string,
  ifcopenshellWheel: string,
  allowScripts: boolean,
) {
  progress("Loading Python (Pyodide)…");
  // Load Pyodide from the configured URL (CDN by default, can be self-hosted).
  const { loadPyodide } = await import(/* @vite-ignore */ `${pyodideUrl}pyodide.mjs`);
  const py: PyodideInterface = await loadPyodide({ indexURL: pyodideUrl });

  progress("Loading IfcOpenShell…");
  await py.loadPackage(["micropip", "numpy", "shapely"]);
  const manifest = await (await fetch(new URL("wheels/manifest.json", baseUrl))).json();
  const ifcwizardWheel = new URL(`wheels/${manifest.ifcwizard}`, baseUrl).href;
  const micropip = py.pyimport("micropip");
  // openpyxl = Excel support (pure Python, from PyPI). Pinned on purpose: an
  // unpinned package would load whatever version PyPI serves today (supply chain).
  // ifcpatch = whole-model recipes (move, merge, ...), same version as IfcOpenShell.
  // ifc5d = standard base quantities, same version as IfcOpenShell.
  await micropip.install([
    ifcopenshellWheel,
    ifcwizardWheel,
    "openpyxl==3.1.5",
    "ifcpatch==0.8.5",
    "ifc5d==0.8.5",
    "toposort==1.10",
  ]);

  py.FS.mkdirTree(WORKSPACE);
  progress("Preparing nodes…");
  const specs = py.runPython(`
import os
os.chdir("${WORKSPACE}")
os.environ["IFCWIZARD_WORKSPACE"] = "${WORKSPACE}"
os.environ["IFCWIZARD_FLAT_WORKSPACE"] = "1"  # file names only: everything lands in the workspace
import ifcwizard.web
ifcwizard.web.init(allow_scripts=${allowScripts ? "True" : "False"})
`) as string;
  pyodide = py;
  return JSON.parse(specs);
}

const py = () => requirePyodide();

function requirePyodide(): PyodideInterface {
  if (!pyodide) throw new Error("Engine is not ready yet");
  return pyodide;
}

async function handle(request: WorkerRequest): Promise<unknown> {
  switch (request.type) {
    case "init":
      return init(
        request.baseUrl,
        request.pyodideUrl,
        request.ifcopenshellWheel,
        request.allowScripts,
      );
    case "run": {
      const py = requirePyodide();
      const run = py.pyimport("ifcwizard.web").run;
      return JSON.parse(run(request.graph, request.viewNode) as string);
    }
    case "writeFile":
      requirePyodide().FS.writeFile(workspacePath(request.name), request.data);
      return null;
    case "readFile":
      return requirePyodide().FS.readFile(workspacePath(request.name));
    case "deleteFile":
      requirePyodide().FS.unlink(workspacePath(request.name));
      return null;
    case "scene":
      return scene(request.known, request.exact);
    case "elementInfo": {
      const info = py().pyimport("ifcwizard.web").element_info(request.model, request.elementId);
      return JSON.parse(info as string);
    }
    case "listFiles": {
      const fs = requirePyodide().FS;
      return (fs.readdir(WORKSPACE) as string[])
        .filter((n) => n !== "." && n !== "..")
        .map((name) => ({ name, size: fs.stat(`${WORKSPACE}/${name}`).size as number }));
    }
  }
}

/**
 * The 3D scene. Fast way: Python sends each model as IFC text, IFClite computes the
 * triangles here. Exact way (asked for, or IFClite failed): IfcOpenShell in Python.
 * Bytes arrive as Uint8Array; the buffers are transferred to the editor, not copied.
 */
async function scene(known: string[], exact: boolean): Promise<SceneData> {
  // big models take a while: report the elements done now and then
  const report = (done: number, total: number) =>
    postMessage({ type: "sceneProgress", done, total } satisfies WorkerResponse);
  const ask = (sources: boolean): SceneData => {
    const py = requirePyodide();
    const knownPy = py.toPy(known);
    const proxy = py.pyimport("ifcwizard.web").scene(knownPy, report, sources);
    knownPy.destroy();
    const data = proxy.toJs({ dict_converter: Object.fromEntries }) as SceneData;
    proxy.destroy();
    return data;
  };
  if (exact) return ask(false);
  const data = ask(true);
  try {
    const origin = data.origin ?? [0, 0, 0];
    for (const model of data.models as (SceneModel & { source?: Uint8Array })[]) {
      if (!model.source) continue;
      const mesh = await liteMesh(model.source, model.elements as SceneElement[], origin, report);
      delete model.source;
      Object.assign(model, mesh);
    }
    return data;
  } catch (err) {
    console.warn("IFClite failed, computing the 3D view with IfcOpenShell", err);
    return ask(false);
  }
}

// Requests are handled one after another (Python is single-threaded anyway).
let queue: Promise<unknown> = Promise.resolve();
self.onmessage = (event: MessageEvent<WorkerRequest>) => {
  const request = event.data;
  queue = queue.then(async () => {
    try {
      const result = await handle(request);
      const transfer = buffersIn(result);
      postMessage({ id: request.id, ok: true, result } satisfies WorkerResponse, { transfer });
    } catch (err) {
      const error = err instanceof Error ? err.message : String(err);
      postMessage({ id: request.id, ok: false, error } satisfies WorkerResponse);
    }
  });
};

/** The ArrayBuffers inside a result, so postMessage can move them instead of copying. */
function buffersIn(value: unknown, found: Set<ArrayBuffer> = new Set(), depth = 0): ArrayBuffer[] {
  if (value instanceof Uint8Array) {
    if (value.buffer instanceof ArrayBuffer) found.add(value.buffer);
  } else if (Array.isArray(value) && depth < 4) {
    for (const item of value) buffersIn(item, found, depth + 1);
  } else if (value && typeof value === "object" && depth < 4) {
    for (const item of Object.values(value)) buffersIn(item, found, depth + 1);
  }
  return [...found];
}
