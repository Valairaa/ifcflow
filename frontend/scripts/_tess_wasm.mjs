// Tessellation in Pyodide (as in the browser): new pipeline vs. OpenCascade on a sample.
import { readFile } from "node:fs/promises";
import { loadPyodide } from "pyodide";
const root = new URL("../../", import.meta.url);
const manifest = JSON.parse(await readFile(new URL("frontend/public/wheels/manifest.json", root)));
const py = await loadPyodide({ stdout: (s) => console.log(s), stderr: (s) => console.log(s) });
await py.loadPackage(["micropip", "numpy", "shapely"]);
py.FS.writeFile(`/tmp/${manifest.ifcwizard}`, await readFile(new URL(`frontend/public/wheels/${manifest.ifcwizard}`, root)));
await py.pyimport("micropip").install([
  "https://ifcopenshell.github.io/wasm-wheels/ifcopenshell-0.8.5-cp313-cp313-pyodide_2025_0_wasm32.whl",
  `emfs:/tmp/${manifest.ifcwizard}`,
]);
py.FS.writeFile("/tmp/m.ifc", await readFile(process.argv[2]));
py.runPython(`
import time, collections, ifcopenshell
from ifcwizard import shapes
from ifcwizard.scene import tessellate, HIDDEN_CLASSES
t = time.perf_counter(); f = ifcopenshell.open("/tmp/m.ifc"); print(f"open: {time.perf_counter()-t:.1f}s", flush=True)
t = time.perf_counter(); last = [0]
def progress(done, total):
    if done - last[0] >= 1000: print(f"  {done}/{total} after {time.perf_counter()-t:.0f}s", flush=True); last[0] = done
m = tessellate(f, progress)
print(f"NEW tessellate: {time.perf_counter()-t:.1f}s elements={len(m.elements)}", flush=True)
hidden = [e for c in HIDDEN_CLASSES for e in f.by_type(c)]
sample = sorted(shapes.candidates(f, hidden))
import random; random.Random(1).shuffle(sample); sample = [f.by_id(i) for i in sample[:300]]
t = time.perf_counter(); n = sum(1 for _ in shapes._iterate(f, shapes.EXACT, include=sample))
dt = time.perf_counter() - t
print(f"OCC on 300 random elements: {dt:.1f}s -> whole model about {dt * len(shapes.candidates(f, hidden)) / 300:.0f}s", flush=True)
`);
