// Log every element id the CGAL pass yields in Pyodide (find the one it hangs on).
import { readFile, appendFileSync } from "node:fs";
import { readFile as rf } from "node:fs/promises";
import { loadPyodide } from "pyodide";
const out = process.argv[3];
const log = (s) => appendFileSync(out, s + "\n");
const root = new URL("../../", import.meta.url);
const manifest = JSON.parse(await rf(new URL("frontend/public/wheels/manifest.json", root)));
const py = await loadPyodide({ stdout: log, stderr: log });
await py.loadPackage(["micropip", "numpy", "shapely"]);
py.FS.writeFile(`/tmp/${manifest.ifcwizard}`, await rf(new URL(`frontend/public/wheels/${manifest.ifcwizard}`, root)));
await py.pyimport("micropip").install(["https://ifcopenshell.github.io/wasm-wheels/ifcopenshell-0.8.5-cp313-cp313-pyodide_2025_0_wasm32.whl", `emfs:/tmp/${manifest.ifcwizard}`]);
py.FS.writeFile("/tmp/m.ifc", await rf(process.argv[2]));
py.runPython(`
import time, ifcopenshell
from ifcwizard import shapes
from ifcwizard.scene import HIDDEN_CLASSES
f = ifcopenshell.open("/tmp/m.ifc")
hidden = [e for c in HIDDEN_CLASSES for e in f.by_type(c)]
wanted = shapes.candidates(f, hidden)
cutting = [f.by_id(i) for i in sorted(wanted) if shapes._needs_cutting(f.by_id(i))]
t = time.perf_counter()
for n, sh in enumerate(shapes._iterate(f, shapes.FAST, exclude=hidden + cutting)):
    print(f"{n} {sh.id} {time.perf_counter()-t:.1f}")
print("DONE")
`);
