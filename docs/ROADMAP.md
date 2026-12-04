# Roadmap

Work top to bottom. Each item should become its own commit.

## MVP: before the repository goes public

- [x] Core engine: topological run, caching, errors per node
- [x] Lists / data trees: item/list access, longest list, Flatten, Graft, Filter
- [x] Node generator for all IfcOpenShell `api` + `util` functions
- [x] Hand-written core nodes: Load/New/Save IFC, Select, Get/Set Property
- [x] Engine in the browser (Pyodide), optional local server
- [x] Import/export: CSV, Excel, JSON, IFC; Match Table ↔ Elements; Link Document
- [x] Graph download/upload, autosave, share link, clipboard
- [x] Embedding API (iframe + postMessage)
- [ ] **Try it in a real browser** with real models (Chrome, Firefox, Safari)
- [x] Tool library grouped by task + IfcOpenShell hierarchy (topic › module), spotlight
      search, info panel with readable results, light/dark design; simple / professional
      mode, start screen
- [x] IfcPatch: move/rotate, merge, extract, unit, GlobalIds, schema; all recipes as nodes
- [x] Logic (if/else, and/or/not, all/any) and vector nodes (vectors, normals, axes, ...)
- [x] Light / dark / system theme switch (title bar and menu)
- [x] 3D view next to the node editor (split view, like Blender): highlight, pick, element details
- [x] 3D: section plane, measure (corner snapping), vectors / points as arrows
- [x] Filter Elements (condition as a sentence), Map Values (if -> then table), colours
      with legend, clash results in 3D, pick in 3D -> node, frames, hints with fixes
- [x] Paste cells from Excel; rules table → property sets; clash check (pipes × walls)
- [x] Construct / Deconstruct Element, Remove Elements; geometry nodes with
      booleans (union / difference / intersection) back into new IFC elements
- [x] A graph that edits a model starts from a freshly loaded model on every run
      (its edits taken back instead of opening it again, `core/reuse.py`)
- Friendly nodes for the most used IfcOpenShell modules, step by step:
  - [x] attributes, spatial structure (Create Project, Storeys, Move to Storey)
  - [x] types, materials, classification (eBKP-H, Uniclass, …)
  - [x] quantities (volume, areas, lengths → Qto sets), Set Psets
  - [ ] next: openings / voids, profiles and layers, georeferencing, IDS check
- [ ] **3D preview**: render the model and highlight elements of the selected
      node (e.g. three.js + IfcOpenShell geometry → glTF, both run in the browser)
- [ ] glTF export node
- [ ] IDS check node (`ifctester`, pure Python, works in Pyodide)
- [x] IFC2X3 owner history; every IFC node tested and validated in IFC2X3, IFC4, IFC4X3
- [ ] Faster re-runs of editing graphs (today the model is reloaded on every run)
- [x] Example graphs with a small sample IFC (Excel export, clash, rules, walls)
- [ ] More examples: IDS check, quantities, classification, room book
- [x] Translate built-in node names and descriptions (DE/FR)
- [ ] Clash check: ignore touching elements (penetration depth), clash groups by storey
- [ ] "Stop" button: end a long or endless run by restarting the worker (SECURITY.md T6/T9)
- [ ] Self-hosting bundle of Pyodide + wheels, strict CSP (SECURITY.md §3)
- [ ] Legal check of LICENSE / Contributor Assignment Agreement by a lawyer
- [x] CLA bot on GitHub (.github/workflows/cla.yml); repository public, editor on GitHub Pages

## After the MVP

- [ ] Work through [IFCOPENSHELL_COVERAGE.md](IFCOPENSHELL_COVERAGE.md) module by
      module: test generated nodes, write friendly versions of popular ones
- [ ] Group / cluster nodes (save a sub-graph as a reusable node, as a file)
- [ ] Startup speed: generate nodes lazily, cache Pyodide packages offline (service worker)
- [ ] Progress and cancel for long runs
- [ ] Node packages that users can download/upload (plugins for the browser)
- [ ] "Bundle" download: graph + workspace files as one .zip
- [ ] Publish to PyPI (`pip install ifcwizard`)
