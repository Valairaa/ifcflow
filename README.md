# IfcFlow

**Visual node-based programming for IFC, powered by [IfcOpenShell](https://ifcopenshell.org).**

Build BIM workflows by connecting nodes instead of writing scripts: select
elements, read and write properties, check and export models. It runs
standalone in the browser, so you don't need Blender or Rhino.

> **Status:** pre-alpha, under active development. Not ready for production use.

## Features

- **Node editor in the browser** with typed, colour-coded ports, quick search
  (double-click), wire-drop to add connected nodes, undo/redo, copy/paste
- **Every IfcOpenShell function as a node**: about 670 nodes are generated
  automatically from `ifcopenshell.api` and `ifcopenshell.util`
  (see [docs/IFCOPENSHELL_COVERAGE.md](docs/IFCOPENSHELL_COVERAGE.md))
- **Friendly core nodes**: Load/Save IFC, Select (selector syntax such as
  `IfcWall, Pset_WallCommon.IsExternal=TRUE`), Get/Set Property, lists, math,
  Python Script
- **Lists and data trees** that work like Grasshopper: item/list access,
  longest-list matching, Flatten, Graft, Filter
- **Incremental computation**: only the parts that changed are recomputed,
  and errors are shown on the node that failed
- **Headless mode**: run graphs from the command line or in CI
- **Plugins**: add your own nodes as a separate Python package
- **Graphs saved as plain JSON**, so you can version them with Git
- UI in **German, English and French**

## Quick start

You need Python ≥ 3.11 and Node.js ≥ 20. [uv](https://docs.astral.sh/uv/) is recommended.

```bash
# 1. Backend (Python engine + local server)
uv venv && uv pip install -e ".[server,dev]"
uv run ifcflow serve            # http://127.0.0.1:8000

# 2. Editor (second terminal)
cd frontend
npm install
npm run dev                     # open http://localhost:5173
```

Without the editor:

```bash
uv run ifcflow run examples/create_walls.json
uv run ifcflow run examples/external_walls.json --set load.path=my_model.ifc
uv run ifcflow nodes --search pset
```

## Project layout

```
src/ifcflow/
  core/          engine, graph model, node base class, list matching (no IFC code)
  nodes/         built-in nodes + generator for IfcOpenShell nodes
  server/        local HTTP API for the editor (FastAPI)
  introspect.py  reads IfcOpenShell function signatures
  cli.py         `ifcflow` command
frontend/        browser editor (React + React Flow + TypeScript)
examples/        example graphs
tools/           developer scripts (e.g. IfcOpenShell coverage list)
docs/            architecture, roadmap, coverage
tests/           pytest tests
```

More: [Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) ·
[Contributing](CONTRIBUTING.md)

## License

IfcFlow is **open source** under the
[GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0-only).

- Students, researchers, hobbyists and companies may use, study, change and
  share it for free, under the terms of the AGPL.
- If you distribute IfcFlow or offer a modified version **as a network
  service**, you must publish your source code under the AGPL as well.
- If you want to use IfcFlow in a **closed-source product or service**, you
  can get a **commercial license**. See [COMMERCIAL.md](COMMERCIAL.md).

Contributors sign a [Contributor License Agreement](CLA.md), which makes this
dual licensing possible. Third-party components and their licenses:
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

IfcFlow is an independent project. It is not affiliated with or endorsed by
the IfcOpenShell project, buildingSMART, Robert McNeel & Associates
(Grasshopper/Rhino) or the Blender Foundation.
