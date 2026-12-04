# IFC Wizard

**Visual node-based programming for IFC, powered by [IfcOpenShell](https://ifcopenshell.org).**

Build BIM workflows by connecting nodes instead of writing scripts: select
elements, read and write properties, combine IFC with Excel and documents,
and export the results. You don't need Blender or Rhino.

**Everything runs on your own computer.** The editor loads Python and
IfcOpenShell into the browser as WebAssembly. Your models never leave your
machine (the optional AI in the wizard sends only your sentence), and the website hosting IFC Wizard only serves static files. That
makes it easy to embed into other tools ([docs/EMBEDDING.md](docs/EMBEDDING.md)).

**▶ Open IFC Wizard: <https://valairaa.github.io/ifcwizard/>**. No installation
and no account needed. It runs locally in your browser.

> **Status:** pre-alpha, under active development. Not ready for production use.

## Features

- **Wizard for planners**: "What do you want to do?" — describe the task in
  your own words (German, English, French) or pick a card: base quantities,
  storey names, sorting elements into storeys, proxies into proper IFC
  classes, classification (e.g. eBKP-H), layer model, zone model, colouring.
  A few plain questions later the wizard builds the nodes (framed and
  titled) and runs them; every step stays visible and editable. Works
  offline; try it with the bundled sample building. Recipes are plain JSON
  ([recipes/recipes.json](recipes/recipes.json)), tested on the sample building
- **Guided building: what comes before, what comes next**: select any of the
  ~770 tools and it shows which tools deliver its open inputs or fit in
  between on a wire (left of the node, in the story under the chosen step)
  and which can follow (below it); a click adds and wires the node.
  Steps follow up sensibly: a table after "Set Property" lists that
  property. The *Story* view reads the work as sentences, step by step, and
  missions on a learning landscape teach it on the sample building
  ([docs/GUIDED_BUILDING.md](docs/GUIDED_BUILDING.md))
- **Build on a sample, then run on the whole model**: on a big model choose
  "Sample ~100 / ~300 / ~1000" in the title bar. The nodes then run on the
  elements in a random box (a column through all storeys, with their
  properties, types, materials, openings and storeys) and the 3D view shows
  only them: a 132 MB model answers in under a second instead of 18 s. The
  dice draws a new box; "Whole model" runs everything on the full model. The
  graph keeps the real file, only the run reads `<name>.sample.ifc`
- **Optional: build it with AI** when no card fits: with your own Anthropic
  API key, Claude turns your sentence into a graph. Only the sentence and the
  list of tools are sent, never your model or file names; the graph is
  checked against the real nodes (no code nodes) before it reaches the canvas
- **Visual programming that looks calm and modern**: a tool library on the
  left, grouped by what you want to do (Model, Find, Build, Properties,
  Check, Geometry, Data & Excel, ...), drag a tool onto the canvas, connect
  output to input, results update live. Spotlight search (⌘K / Ctrl+K or
  double-click), wire-drop to add connected nodes, undo/redo, copy/paste.
  The info panel on the right explains the selected node and shows its
  results as lists and tables. Light and dark mode follow the system
- **3D views next to the nodes** (like Blender's areas and Rhino's
  viewports): split, close and maximise views, Perspective / Top / Front /
  Side (parallel), presets such as "Nodes + 4 views". The eye on a node
  shows the model at that stage of the work (e.g. before elements are deleted). The elements of the selected node light up, a click on
  an element shows its storey, type, materials and property sets. Fast for
  big models: the triangles come from [IFClite](https://github.com/ltplus-ag/ifc-lite)
  (a 132 MB model in seconds), one draw call per model, drawing only when
  something changes. Models in national coordinates (e.g. LV95) stay exact.
  For checking, switch the view to *Exact* (IfcOpenShell's own geometry);
  the nodes always compute with IfcOpenShell
- **3D tools**: section plane (plan or across X / Y), measuring with corner
  snapping, vectors of the selected node as arrows (normals, element axes)
- **For beginners and professionals**: a *Simple* mode with the basic tools
  and compact nodes, a *Professional* mode with everything; start screen
  with one-click examples and a sample model
- **Every IfcOpenShell function as a node**: about 650 nodes are generated,
  sorted by topic and module (e.g. Material & information › Property sets),
  marked as "reads" or "edits"
  automatically from `ifcopenshell.api` and `ifcopenshell.util`
  (see [docs/IFCOPENSHELL_COVERAGE.md](docs/IFCOPENSHELL_COVERAGE.md))
- **Friendly core nodes**: Load/Save IFC, Select (selector syntax such as
  `IfcWall, Pset_WallCommon.IsExternal=TRUE`), Get/Set Property, lists, math,
  Python Script
- **Lists and data trees** as known from visual programming tools: item/list access,
  longest-list matching, Flatten, Graft, Filter
- **Incremental computation**: only the parts that changed are recomputed,
  and errors are shown on the node that failed. A graph that edits a big
  model doesn't open it again after every change: the last run's edits are
  taken back (ZEGA, 132 MB: 1.7 s instead of 18 s)
- **Import / export**: IFC, Excel (.xlsx), CSV, JSON; paste cells straight
  from Excel; match table rows to elements by GlobalId or property; link PDFs
  and drawings as document references
- **No-code rules**: a table "Query | Pset | Property | Value" writes property
  sets by if-then rules
- **Clash check** between any two groups (e.g. pipes × walls), with clearance;
  in 3D group A is red and B orange, a click on a row of the clash list zooms
  to the two elements,
  running in the browser
- **Construct / deconstruct elements**: explode an element into class, name,
  storey, property sets, materials and position; create new elements from
  a shape, a storey and property sets
- **Structure and classification without code**: create project and
  storeys, move elements to a storey, set attributes, assign types and
  materials, add classification codes (e.g. eBKP-H) also from Excel lists,
  calculate quantities and store them as Qto sets
- **Restructure a model without code**: "Name Storeys" (1.UG, EG, 1.OG ...,
  or 00 / 01, Level 0 / 1, or your own list; long names like "Erdgeschoss"),
  "Sort into Storeys" (puts every element into the storey it stands in),
  "Change IFC Class" (e.g. proxies into walls, GlobalId and data kept) and
  "Classify by Table" (Query | Code | Name rows, e.g. eBKP-H, from Excel)
- **Layer model**: "Split into Layers" turns every layered wall, slab or
  roof into one part per material layer (IfcBuildingElementPart with its
  material and shape, openings included), with a table of volumes per
  material, e.g. for life cycle assessment or costs
- **Zone model from the space model**: "Zones from Spaces" groups spaces by
  a value (apartment, fire compartment, use, ...) into IfcZone groups and,
  from IFC4 on, IfcSpatialZone bodies with the space volumes melted into one
  shape and a purpose (thermal, fire safety, ...), with floor area and volume
- **Base quantities in one step**: "Generate Base Quantities" writes the
  standard sets of the IFC standard (Qto_WallBaseQuantities,
  Qto_SpaceBaseQuantities, ...) with gross and net values, computed by
  IfcOpenShell's ifc5d, for the whole model or selected elements, plus a
  table with units ("NetVolume [m³]") ready for Excel
- **Geometry and booleans**: take the shape of elements, union / difference /
  intersection, boxes, move, volume. Results become new IFC elements
  (computed by IfcOpenShell's kernel, also in the browser)
- **Conditions as sentences**: "Filter Elements" with e.g.
  `IsExternal = wahr und Volumen > 2 oder Name enthält "Aussen"` (German,
  English, French; properties, class, storey, material, classification,
  quantities measured from the shape when missing). Read by a small parser,
  never run as code. "Elements to Table", "Color by" and "Match Table" read
  the same names
- **Frames around node groups** (Ctrl+G): title, colour, resizable; moving a
  frame moves the nodes inside; saved with the graph
- **Pick in 3D -> node**: click (Shift / Cmd click for more) elements in 3D,
  "Use as selection" creates a node with exactly these elements, connected
  to the node that provides the model
- **Colours in 3D**: "Color by Property" (e.g. fire rating, class, storey,
  volume as a blue-to-red scale, or your own colour table) with a legend,
  and "Color" for elements or shapes; only the view changes, not the model
- **Excel / CSV / JSON in both directions**: "Table to Model" writes the
  columns of a table as properties onto the elements (matched by GlobalId,
  Name, Tag or any property, with a report of what did not match); "Update
  Excel" writes values into your existing Excel file (matching rows updated,
  new columns added, formatting and other sheets kept)
- **Map values with an "if -> then" table** (like IFS in Excel): EI30 ->
  orange, "> 100" -> blue, "EI*" -> grey, "*" -> everything else; type the
  rows or paste them from Excel
- **Logic and vectors**: if / else, and, or, not,
  all / any (per list item); vectors and points, add / subtract / cross,
  dot product, angle, rotate, distance, surface normals of shapes, the
  local axes of elements, move shapes along a vector
- **Whole models with IfcPatch**: move and turn a model, merge models,
  extract elements into a new model, convert the length unit, new GlobalIds,
  change the IFC schema on request; every IfcPatch recipe is also an advanced node
- **No account needed**: autosave, download/upload graphs, share a graph as
  a link, copy/paste nodes between tabs
- **Headless mode**: run graphs from the command line or in CI
- **Plugins**: add your own nodes as a separate Python package
- **Graphs saved as plain JSON**, so you can version them with Git
- **IFC2X3, IFC4 and IFC4X3**: every IFC node is tested in all three, and the
  results pass IfcOpenShell's schema validation (no silent conversion)
- UI in **German, English and French**

## Quick start

### Use it in your browser (no installation)

Open **<https://valairaa.github.io/ifcwizard/>** in a current browser (Chrome,
Edge, Firefox or Safari) on your computer. The editor runs on your machine:
the website only delivers the program, and your IFC and Excel files are
opened locally and are never uploaded. The first visit downloads Python and
IfcOpenShell (about 30 MB). After that they come from the browser cache.
Your work is saved automatically in this browser.

### Run it from the source code

You need Node.js ≥ 20, Python ≥ 3.11 and [uv](https://docs.astral.sh/uv/).

```bash
# Editor (Python runs in the browser, no backend needed)
cd frontend
npm install
npm run dev                     # open http://localhost:5173
```

The first start downloads Pyodide and IfcOpenShell (about 30 MB). After
that, the browser caches them.

Python package, tests and headless mode:

```bash
uv venv && uv pip install -e ".[dev]"
uv run pytest
(cd frontend && npm test)       # editor logic (Node's test runner)
uv run ifcwizard run examples/create_walls.json
uv run ifcwizard run examples/external_walls.json --set load.path=my_model.ifc
uv run ifcwizard nodes --search pset
```

Optional local server (instead of the browser engine): run `uv run ifcwizard serve`,
then open the editor with `http://localhost:5173/?engine=server`.

### Hosting

`npm run build` (in `frontend/`) creates static files in `frontend/dist/`
that work on any web space, in any sub-folder. The public version is
published by [.github/workflows/pages.yml](.github/workflows/pages.yml) to
GitHub Pages after CI passed on `main`. If you host a modified version, set
`VITE_SOURCE_URL` to your source code (AGPL-3.0 §13); for a host that must
never run Python scripts, build with `VITE_IFCWIZARD_SCRIPTS=off`
([docs/SECURITY.md](docs/SECURITY.md)).

## Project layout

```
src/ifcwizard/
  core/          engine, graph model, node base class, list matching (no IFC code)
  nodes/         built-in nodes + generator for IfcOpenShell nodes
  server/        optional local HTTP API (FastAPI)
  web.py         bridge for the in-browser engine (Pyodide)
  tables.py      CSV / Excel / JSON tables
  introspect.py  reads IfcOpenShell function signatures
  cli.py         `ifcwizard` command
frontend/        browser editor (React + React Flow + TypeScript, Pyodide worker)
examples/        example graphs
tools/           developer scripts (e.g. IfcOpenShell coverage list)
docs/            architecture, roadmap, coverage
tests/           pytest tests
```

More: [Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) ·
[Embedding](docs/EMBEDDING.md) · [Security](docs/SECURITY.md) · [Contributing](CONTRIBUTING.md)

## License

Copyright (C) 2026 Lukas Stöckli

IFC Wizard is dual-licensed:

- **Open source**: [GNU Affero General Public License v3.0 or later](LICENSE) (AGPL-3.0-or-later). You may use, change and share it. If you distribute IFC Wizard, or a program that includes it, or let others use it over a network (e.g. as a web service), you must publish the complete source code of your version under the AGPL as well.
- **Commercial license**: for integrating IFC Wizard into a closed-source product or service without the AGPL obligations. Ask via [GitHub](https://github.com/Valairaa).

Graphs (`.json` files) you create with IFC Wizard and the IFC models you process with it are your own data; the AGPL does not apply to them.

Third-party components and their licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

### Contributing

Contributions are welcome. Before a pull request can be merged, you agree to the [Contributor Assignment Agreement](CLA.md): you assign the copyright of your contribution to the maintainer, who in turn keeps the project available under an open source license. This allows offering the commercial license without asking every contributor. Details in [CONTRIBUTING.md](CONTRIBUTING.md).

IFC Wizard is an independent project. It is not affiliated with or endorsed by
the IfcOpenShell project, buildingSMART, Robert McNeel & Associates
(Grasshopper/Rhino) or the Blender Foundation.
