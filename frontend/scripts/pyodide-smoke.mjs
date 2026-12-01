// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Smoke test for the in-browser engine, run in Node.js (same Pyodide as the
// browser): installs IfcOpenShell (WebAssembly) + the ifcwizard wheel and runs
// examples/create_walls.json.
//
//   npm run wheel && npm run test:pyodide
import { readFile } from "node:fs/promises";
import { loadPyodide } from "pyodide";

const IFCOPENSHELL_WHEEL =
  "https://ifcopenshell.github.io/wasm-wheels/ifcopenshell-0.8.5-cp313-cp313-pyodide_2025_0_wasm32.whl";

const root = new URL("../../", import.meta.url);
const manifest = JSON.parse(await readFile(new URL("frontend/public/wheels/manifest.json", root)));

const started = Date.now();
const py = await loadPyodide();
await py.loadPackage(["micropip", "numpy", "shapely"]);

// Put the local wheel into Pyodide's virtual file system and install it from there.
const wheelBytes = await readFile(new URL(`frontend/public/wheels/${manifest.ifcwizard}`, root));
py.FS.writeFile(`/tmp/${manifest.ifcwizard}`, wheelBytes);
const micropip = py.pyimport("micropip");
await micropip.install([
  IFCOPENSHELL_WHEEL,
  `emfs:/tmp/${manifest.ifcwizard}`,
  "openpyxl==3.1.5",
  "ifcpatch==0.8.5",
  "ifc5d==0.8.5",
  "toposort==1.10",
]);

const specs = JSON.parse(py.runPython("import ifcwizard.web; ifcwizard.web.init()"));
console.log(`Nodes: ${specs.length} (startup ${((Date.now() - started) / 1000).toFixed(1)} s)`);

const graph = await readFile(new URL("examples/create_walls.json", root), "utf8");
const answer = JSON.parse(py.pyimport("ifcwizard.web").run(graph));
if (answer.error) throw new Error(answer.error);
for (const [id, r] of Object.entries(answer.results)) {
  console.log(`${id.padEnd(8)} ${r.status}${r.error ? `  ${r.error}` : ""}`);
}
const panel = JSON.stringify(answer.results.panel.outputs.data);
if (panel !== "[true,false,true]") throw new Error(`Unexpected panel output: ${panel}`);

// The start-screen examples that use the sample model (like a click in the editor)
py.FS.mkdirTree("/workspace");
py.FS.writeFile(
  "/workspace/sample_model.ifc",
  await readFile(new URL("examples/sample_model.ifc", root)),
);
py.runPython(`import os; os.chdir("/workspace"); os.environ["IFCWIZARD_WORKSPACE"] = "/workspace"`);
for (const name of ["ifc_to_excel", "clash_pipes_walls", "merge_walls"]) {
  const example = await readFile(new URL(`examples/${name}.json`, root), "utf8");
  for (const run of [1, 2]) {
    // twice: the second run uses the cache and must give the same result
    const result = JSON.parse(py.pyimport("ifcwizard.web").run(example));
    if (result.error) throw new Error(`${name}: ${result.error}`);
    const failed = Object.entries(result.results).filter(([, r]) => r.status !== "ok");
    if (failed.length) throw new Error(`${name} (run ${run}): ${JSON.stringify(failed)}`);
  }
  console.log(`example ${name} ok`);
}

// 3D view: the scene of the last run (merge_walls) as typed-array buffers
{
  const proxy = py.pyimport("ifcwizard.web").scene(py.toPy([]));
  const scene = proxy.toJs({ dict_converter: Object.fromEntries });
  proxy.destroy();
  const model = scene.models[0];
  if (!(model.positions instanceof Uint8Array) || model.indices.byteLength === 0)
    throw new Error(
      `3D scene: unexpected buffers ${Object.prototype.toString.call(model.positions)}`,
    );
  console.log(
    `scene: ${scene.models.length} model(s), ${model.elements.length} elements, ` +
      `${model.indices.byteLength / 12} triangles, ${scene.previews.length} shapes`,
  );
}

// Excel + CSV in the browser (openpyxl from PyPI)
const roundtrip = py.runPython(`
from pathlib import Path
from ifcwizard import tables
rows = [{"GlobalId": "abc", "Area": 12.5}]
ok = all(tables.read_table(tables.write_table(rows, Path(f"/tmp/t{s}"))) == rows for s in (".xlsx", ".csv"))
ok
`);
if (!roundtrip) throw new Error("Excel/CSV roundtrip failed");

// Your own Excel file: values written in, formatting and other sheets kept
const excelUpdated = py.runPython(`
import openpyxl
from pathlib import Path
from ifcwizard import tables
from ifcwizard.nodes.exchange import UpdateExcel
book = openpyxl.Workbook(); book.active.append(["GlobalId", "Name"]); book.active.append(["A1", "x"])
book.create_sheet("Notes"); book.save("/workspace/list.xlsx")
out = UpdateExcel("u").run("list.xlsx", [{"GlobalId": "A1", "Cost": 5}], "GlobalId")
rows = tables.read_table(Path("/workspace") / out["path"])
out["updated"] == 1 and rows[0]["Cost"] == 5 and openpyxl.load_workbook("/workspace/" + out["path"]).sheetnames == ["Sheet", "Notes"]
`);
if (!excelUpdated) throw new Error("Update Excel failed in Pyodide");

// Standard base quantities (ifc5d) on the sample model (millimetres)
const baseQto = py.runPython(`
import ifcopenshell, ifcopenshell.util.element
from ifcwizard.nodes.quantities import GenerateBaseQuantities
f = ifcopenshell.open("/workspace/sample_model.ifc")
done = GenerateBaseQuantities("b").run(f)["elements"]
wall = next(e for e in f.by_type("IfcWall") if e.Name == "Wall South")
q = ifcopenshell.util.element.get_pset(wall, "Qto_WallBaseQuantities")
len(done) > 5 and abs(q["Length"] - 10000) < 1e-6 and abs(q["NetVolume"] - 9) < 1e-6
`);
if (!baseQto) throw new Error("Base quantities (ifc5d) failed in Pyodide");

// Layer model: a wall split into its material layers
const layered = py.runPython(`
import ifcopenshell, ifcopenshell.api.material as m
from ifcwizard.nodes.layers import SplitIntoLayers
f = ifcopenshell.open("/workspace/sample_model.ifc")
wall = next(e for e in f.by_type("IfcWall") if e.Name == "Wall West")
ls = m.add_material_set(f, name="AW", set_type="IfcMaterialLayerSet")
for name, t in (("Putz", 20), ("Beton", 280)):
    layer = m.add_layer(f, layer_set=ls, material=m.add_material(f, name=name))
    m.edit_layer(f, layer=layer, attributes={"LayerThickness": t})
m.assign_material(f, products=[wall], type="IfcMaterialLayerSetUsage", material=ls)
rows = SplitIntoLayers("s").run(f, [wall])["table"]
[round(r["Volume"], 3) for r in rows] == [0.36, 5.04]
`);
if (!layered) throw new Error("Split into Layers failed in Pyodide");

// Zone model: two spaces melted into one zone body
const zoned = py.runPython(`
import ifcopenshell
from ifcwizard.mesh import box
from ifcwizard.nodes.elements import CreateElement
from ifcwizard.nodes.zones import ZonesFromSpaces
f = ifcopenshell.open("/workspace/sample_model.ifc")
storey = f.by_type("IfcBuildingStorey")[0]
for x in (0.3, 5.3):
    CreateElement("c").run(f, "IfcSpace", "R", box(x, 0.3, 0, 4.85, 5.4, 3), storey, {"Pset_SpaceCommon.Reference": "U1"})
r = ZonesFromSpaces("z").run(f, None, "Pset_SpaceCommon.Reference", "THERMAL", True)
len(r["volumes"]) == 1 and abs(r["table"][0]["Volume"] - 2 * 4.85 * 5.4 * 3) < 1e-3
`);
if (!zoned) throw new Error("Zones from Spaces failed in Pyodide");

// Clash check with real geometry (must work single-threaded in WebAssembly)
const clashes = py.runPython(`
import numpy as np, ifcopenshell
import ifcopenshell.api.root, ifcopenshell.api.unit, ifcopenshell.api.context, ifcopenshell.api.geometry
from ifcwizard.nodes.checks import find_clashes
f = ifcopenshell.file(schema="IFC4")
ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject")
ifcopenshell.api.unit.assign_unit(f)
ctx = ifcopenshell.api.context.add_context(f, context_type="Model")
body = ifcopenshell.api.context.add_context(f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx)
def box(cls, x, y, rot):
    e = ifcopenshell.api.root.create_entity(f, ifc_class=cls)
    r = ifcopenshell.api.geometry.add_wall_representation(f, context=body, length=5, height=3, thickness=0.3)
    ifcopenshell.api.geometry.assign_representation(f, product=e, representation=r)
    m = np.eye(4); m[0, 3] = x; m[1, 3] = y
    if rot: m[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
    ifcopenshell.api.geometry.edit_object_placement(f, product=e, matrix=m)
    return e
wall = box("IfcWall", 0, 0, False)
pipes = [box("IfcPipeSegment", 2, -1, True), box("IfcPipeSegment", 20, 20, False)]
len(find_clashes(f, pipes, [wall]))
`);
if (clashes !== 1) throw new Error(`Clash check found ${clashes} clashes, expected 1`);

// Boolean with IfcOpenShell's kernel, then back into a new IFC element
const volume = py.runPython(`
import ifcopenshell
from ifcwizard import mesh
from ifcwizard.nodes.elements import CreateElement
shape = mesh.boolean([mesh.box(0, 0, 0, 2, 2, 2)], [mesh.box(1, 1, 1, 2, 2, 2)], "union")
model = ifcopenshell.file(schema="IFC4")
element = CreateElement("c").run(model, "IfcWall", "W", shape, None, None)["element"]
round(mesh.element_mesh(element).volume, 6)
`);
if (volume !== 15) throw new Error(`Boolean union gave ${volume} m³, expected 15`);

// IFC2X3 needs an owner history on every new object
const ownerOk = py.runPython(`
model = ifcopenshell.file(schema="IFC2X3")
wall = CreateElement("c").run(model, "IfcWall", "W", shape, None, None)["element"]
wall.OwnerHistory is not None and round(mesh.element_mesh(wall).volume, 6) == 15
`);
if (!ownerOk) throw new Error("Creating an element in IFC2X3 failed");

// Host setting scripts=off: the engine refuses Python Script nodes
const refused = py.runPython(`
import json, ifcwizard.web
ifcwizard.web.init(allow_scripts=False)
g = {"format_version": 1, "edges": [], "nodes": [{"id": "s", "type": "script.python", "values": {"code": "result = 1"}}]}
r = json.loads(ifcwizard.web.run(json.dumps(g)))["results"]["s"]
ifcwizard.web.init(allow_scripts=True)
r["status"] == "error"
`);
if (!refused) throw new Error("scripts=off did not stop the Python Script node");
// IfcPatch: move and turn the whole model, then merge it with a copy
const patched = py.runPython(`
from ifcwizard.nodes.patch import MergeModels, MoveRotateModel
import ifcopenshell.util.placement
model = ifcopenshell.file(schema="IFC4")
ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject")
ifcopenshell.api.unit.assign_unit(model)
wall = CreateElement("c").run(model, "IfcWall", "W", shape, None, None)["element"]
MoveRotateModel("m").run(model, 10, 0, 0, 90, True)
x = ifcopenshell.util.placement.get_local_placement(wall.ObjectPlacement)[0, 3]
merged = MergeModels("g").run(model, [ifcopenshell.file.from_string(model.to_string())])["file"]
round(x, 6) == 10 and len(merged.by_type("IfcWall")) == 2 and ${specs.some((s) => s.type_id === "patch.recipe.Migrate") ? "True" : "False"}
`);
if (!patched) throw new Error("IfcPatch (move/rotate, merge, recipe nodes) failed");
console.log(
  "OK: the engine works inside Pyodide (incl. Excel/CSV, clash check, booleans, IFC2X3, IfcPatch and scripts=off)",
);
