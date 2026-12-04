# Architecture

## The big picture

```
┌───────────────────────── user's browser ─────────────────────────┐
│                                                                  │
│  Editor (React + React Flow)          Web Worker (Pyodide)       │
│  ┌───────────────────────────┐        ┌───────────────────────┐  │
│  │ canvas, search, files,    │ JSON   │ Python 3.13 (WASM)    │  │
│  │ undo, autosave, share link├───────►│ ifcwizard engine        │  │
│  │                           │◄───────┤ IfcOpenShell (WASM)   │  │
│  └───────────────────────────┘        │ /workspace (files)    │  │
│                                       └───────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
          ▲ static files only (HTML, JS, wheels)
          │
   any web host / bimvibe / GitHub Pages        (no computation here)
```

The **same Python engine** also runs:

- on the command line: `ifcwizard run graph.json` (headless, CI)
- behind a local server: `ifcwizard serve` + editor with `?engine=server`
  (development, or very large models on a strong local machine)

## Folders and responsibilities

| Part | Responsibility | Depends on |
|---|---|---|
| `core/` | graph model, node base class, registry, engine, list matching | nothing (pure Python) |
| `nodes/` | the node library (hand-written + generated) | core, IfcOpenShell |
| `introspect.py` | reads IfcOpenShell signatures/docstrings | IfcOpenShell |
| `tables.py`, `workspace.py` | CSV/Excel/JSON and file locations | openpyxl (optional) |
| `web.py` | JSON bridge for the browser worker | core, nodes |
| `sample.py` | a model with only the elements in a box (sample mode, `useSample.ts`) | IfcOpenShell |
| `server/` | optional HTTP API | FastAPI |
| `frontend/src/engine/` | starts the worker, `EngineClient` interface | Pyodide |
| `frontend/src/` | editor UI | React Flow |

## How a run works

1. The editor converts the canvas to **graph JSON** (`api.ts → toGraphJson`).
   It's the same format as the saved files.
2. The engine sorts the nodes topologically. Wires must not form loops.
3. For each node it collects the inputs (wire or typed value), then builds a
   **fingerprint** (node type + values + upstream fingerprints + file change
   times). If the fingerprint is unchanged, the cached result is reused.
   Nodes with side effects (save, edit model, script) always run.
   A graph that edits a model starts every run from the model as it was
   opened: the last run's edits are taken back with IfcOpenShell's
   transactions (`core/reuse.py`; ZEGA, 132 MB: 1.7 s instead of 18 s in the
   browser). Above 5 000 changes, or if taking back left a difference, the
   model is opened again.
4. Inputs with **item access** that receive a list run the node once per item
   (**longest-list matching**, recursive for nested lists = data trees).
   Outputs marked `passthrough` (e.g. the IFC file) stay a single value.
5. Errors are stored on the node. Downstream nodes become `skipped`, and
   independent branches still run.

## Nodes

- **Hand-written** (`nodes/*.py`): friendly names, defaults and help.
- **Generated** (`nodes/generated.py`): one node per IfcOpenShell `api`/`util`
  function. Port types come from the type hints, `Literal[...]` becomes a
  dropdown, and api nodes pass the `file` through for chaining.
  Coverage: [IFCOPENSHELL_COVERAGE.md](IFCOPENSHELL_COVERAGE.md).
- **Plugins**: separate packages with the entry point group `ifcwizard.nodes`.

`type_id`s are permanent: saved graphs reference them.

## The 3D view

The main area is divided into views like the areas in Blender or the
viewports in Rhino (`frontend/src/layout.ts`, a tree of splits and panes).
Every pane has a header: what it shows (Nodes or 3D), the camera
(Perspective, or the parallel views Top, Front, Side), split right / down,
maximise (also double-click the header) and close. There is one node editor
and at most 4 3D views (each is a WebGL context). Title bar presets: Nodes,
Nodes + 3D, Nodes + 4 views, 3D. The layout is remembered in the browser.
All 3D views share the model buffers the editor keeps (one request to Python).

1. After each run, `web.run` remembers what every node produced
   (`scene.collect`, called right after the node ran, like the JSON
   conversion: elements deleted later are never touched).
2. `web.scene(known)` returns the models in their final state (versions that a
   node replaced with a NEW model object, e.g. before "Convert Length Unit",
   are left out) and the shapes of all geometry outputs.
3. Each model is tessellated by IfcOpenShell once into ONE triangle buffer
   (metres, world coordinates) with a table triangle -> element. The buffers
   are bytes and travel to the browser as typed arrays (no JSON, no copy).
   Models the view already has (`known`) are not sent again. While a model
   is computed, the 3D view shows how many elements are done.

   **Two ways to get the triangles** (menu "…" → 3D view: Fast / Exact):
   - *Fast* (default in the browser): [IFClite](https://github.com/ltplus-ag/ifc-lite)
     runs in its own worker (`frontend/src/engine/ifclite.worker.ts`), in
     parallel to Python. Every uploaded `.ifc` goes to it at once, so the
     model is visible after about 3 s while IfcOpenShell still opens it for
     the nodes (13 s for 132 MB). `web.scene(sources=True)` then sends each
     model's element table plus either the workspace file name (geometry
     unchanged since Load IFC, `sources.py`: the triangles are ready) or
     the IFC text written anew (`file.to_string()`). The editor combines
     both (`BrowserEngine.scene`). If IFClite fails, IfcOpenShell computes
     the view and the editor says so.
     The editor doesn't wait for its engine to start (5-8 s): the node
     library comes from `wheels/nodes.json` (written at build time by
     `tools/build_web_wheel.py`, next to `related.json`: which nodes fit
     before and after each node, `related.py`), files go to the Python
     worker's queue, and
     a dropped `.ifc` gets its Load IFC node and shows in 3D right away.
     IFClite computes in batches of 500 elements; each batch is shown as
     soon as it is done (a "draft" part: no edge lines, the camera follows
     until the user moves it), then one model replaces the parts.
   - *Exact*: IfcOpenShell computes the triangles in Python (`scene.tessellate`,
     kernels per element in `shapes.py`: CGAL natively, OpenCascade where
     needed and always in the browser, where CGAL can hang).

   Only the VIEW differs: every node computes with IfcOpenShell either way.
   All coordinates the view gets are minus `origin` (`scene.model_origin`),
   so models in national coordinates (LV95: x = 2 600 000 m) keep
   millimetres in float32 buffers; vectors of node results are shifted too.
4. `frontend/src/viewer/SceneView.ts` draws them with three.js: one draw call
   per model, drawing only when something changed, edge lines up to 400k
   triangles. Elements of the selected node are highlighted with a second
   index list on the same vertex buffers; the rest becomes see-through.
5. Element JSON in the node results carries `model` (the model key), so the
   editor knows which elements to highlight. A click picks an element;
   `web.element_info` returns its storey, type, materials and property sets.

three.js is loaded only when the 3D view is shown (separate chunk).

**Stage of the work ("eye" on a node).** Normally the 3D views show the final
state. With the eye on a node, `web.run(graph, view_node)` tessellates the
models of that node's outputs right after it ran (before later nodes edit or
delete anything), and `web.scene` returns this snapshot instead. The stage is
part of the model version, so the browser never mixes up the two states.

## Downloading results

Writer nodes (Save IFC, Write Table, Write JSON) write into the workspace.
In the browser that is memory of this tab, so the editor offers the file
three ways: a download button on the node, a notice after the run, and the
Files page of the info panel. In the browser only the file name of a path
counts (`IFCWIZARD_FLAT_WORKSPACE=1`), so "C:\\x\\model.ifc" still lands in the
workspace.

## Files and the workspace

Input files (IFC, Excel, CSV, JSON, PDF, ...) are uploaded into the
workspace. In the browser that's a virtual folder that only exists in the
tab's memory. Nodes use plain file names, and export nodes write into the
same folder. The editor lists the files there for download.

## Keeping work without accounts

| Way | Where it lives |
|---|---|
| Autosave | browser `localStorage` (same browser) |
| Download / upload graph | `.json` file |
| Share link | gzip + base64 in the URL **fragment** (`#g=…`), never sent to a server |
| Copy / paste | system clipboard as JSON (between tabs and instances) |

## IFC schemas

IFC2X3, IFC4 and IFC4X3 are supported by IfcOpenShell. IFC Wizard **never
converts schemas silently**: Load/New IFC output the schema, and nodes that
depend on the schema use the attribute names of the file's own schema.

All three are tested: `tests/test_schemas.py` runs every IFC node and the
start-screen examples in IFC2X3, IFC4 and IFC4X3, saves the result and checks
it with IfcOpenShell's validator **including the EXPRESS where rules**. A new
IFC node that is not used there makes the test fail.

Schema differences IFC Wizard handles:

| Topic | IFC2X3 | IFC4 / IFC4X3 |
|---|---|---|
| Owner history | required on every object: the model's own user/application is used, otherwise "IFC Wizard" is added once (`ifcwizard/owner.py`); Save IFC fills gaps left by IfcOpenShell | optional, not created |
| Pipes | `IfcFlowSegment` (+ `IfcPipeSegmentType`) | `IfcPipeSegment` |
| Shapes of new elements | `IfcFacetedBrep` | `IfcPolygonalFaceSet` |
| Classification | `Source`/`Edition` required; system not linked to the project | system linked to the project |
| Codes, document ids | `ItemReference`, `DocumentId` | `Identification` |

A host such as bimvibe can write its logged-in user into IFC2X3 owner
histories with `ifcwizard.owner.set_user(given_name, family_name, organisation)`.

## Legal notes on the design

- The interaction design follows **common visual-programming conventions**
  (as known from Grasshopper, Dynamo, Blender nodes): double-click search,
  wire-drop search, typed coloured ports, item/list access, longest list,
  flatten/graft. These are functional ideas, which copyright does not
  protect. IFC Wizard copies **no** code, icons, names, artwork or
  documentation from those products. Keep it that way: draw your own
  icons, and don't name nodes after another product's trademarked
  components.
- IfcOpenShell (LGPL-3.0) is used as a library and never copied.
- No code from GPL projects (Bonsai, IfcSverchok).
