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
import type { SceneData } from "../types";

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
  | {
      id: number;
      type: "scene";
      known: string[];
      sources: boolean;
      /** Origins the 3D view already uses for uploaded files (keeps the model in place). */
      fileOrigins: Record<string, number[]>;
    }
  | { id: number; type: "elementInfo"; model: string; elementId: number }
  | { id: number; type: "sample"; path: string; ids: string };

/** Messages from the worker back to the editor. */
export type WorkerResponse =
  | { id: number; ok: true; result: unknown }
  | { id: number; ok: false; error: string; fatal?: boolean }
  | { type: "progress"; text: string }
  | { type: "sceneProgress"; done: number; total: number }
  | { type: "nodeStarted"; node: string };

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
      // which step is busy: shown in the toolbar while a big model is computed
      const started = (node: string) =>
        postMessage({ type: "nodeStarted", node } satisfies WorkerResponse);
      return JSON.parse(run(request.graph, request.viewNode, started) as string);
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
      return scene(request.known, request.sources, request.fileOrigins);
    case "elementInfo": {
      const info = py().pyimport("ifcwizard.web").element_info(request.model, request.elementId);
      return JSON.parse(info as string);
    }
    case "sample":
      return JSON.parse(py().pyimport("ifcwizard.web").sample(request.path, request.ids) as string);
    case "listFiles": {
      const fs = requirePyodide().FS;
      return (fs.readdir(WORKSPACE) as string[])
        .filter((n) => n !== "." && n !== "..")
        .map((name) => ({ name, size: fs.stat(`${WORKSPACE}/${name}`).size as number }));
    }
  }
}

/**
 * The 3D scene from Python. `sources`: models come as a file name or IFC text plus
 * their element table, the editor gets the triangles from the IFClite worker
 * (engine/index.ts). Otherwise IfcOpenShell computes the triangles (exact, slow).
 * Bytes arrive as Uint8Array; the buffers are transferred to the editor, not copied.
 */
function scene(
  known: string[],
  sources: boolean,
  fileOrigins: Record<string, number[]>,
): SceneData {
  // big models take a while: report the elements done now and then
  const report = (done: number, total: number) =>
    postMessage({ type: "sceneProgress", done, total } satisfies WorkerResponse);
  const py = requirePyodide();
  const knownPy = py.toPy(known);
  const originsPy = py.toPy(fileOrigins);
  const proxy = py.pyimport("ifcwizard.web").scene(knownPy, report, sources, originsPy);
  knownPy.destroy();
  originsPy.destroy();
  const data = proxy.toJs({ dict_converter: Object.fromEntries }) as SceneData;
  proxy.destroy();
  return data;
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
      // Pyodide is dead after this (e.g. a WebAssembly crash in the geometry kernel)
      const fatal = Boolean((err as { pyodide_fatal_error?: boolean } | null)?.pyodide_fatal_error);
      postMessage({ id: request.id, ok: false, error, fatal } satisfies WorkerResponse);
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
