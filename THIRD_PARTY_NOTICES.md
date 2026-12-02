# Third-party notices

IFC Wizard uses these libraries. Each one keeps its own license. IFC Wizard only
uses them as dependencies and contains **no copied code** from them.

## Python (installed with pip, not bundled)

| Library | License | Note |
|---|---|---|
| [IfcOpenShell](https://ifcopenshell.org) | LGPL-3.0-or-later | Imported as a library. If you ship IfcOpenShell inside an installer or bundle (e.g. Pyodide/WebAssembly), include the LGPL text and let users replace it with their own build. |
| [IfcPatch](https://docs.ifcopenshell.org/ifcpatch.html) | LGPL-3.0-or-later | Imported as a library (part of the IfcOpenShell project); installed from PyPI in the browser, with [toposort](https://pypi.org/project/toposort/) (Apache-2.0) |
| [ifc5d](https://docs.ifcopenshell.org/autoapi/ifc5d/index.html) | LGPL-3.0-or-later | Imported as a library for the standard base quantities (part of the IfcOpenShell project); installed from PyPI in the browser |
| [openpyxl](https://openpyxl.readthedocs.io) | MIT | optional, `excel` extra; installed from PyPI in the browser |
| [FastAPI](https://fastapi.tiangolo.com) | MIT | optional, `server` extra |
| [Uvicorn](https://www.uvicorn.org) | BSD-3-Clause | optional, `server` extra |

## Loaded by the browser at runtime (not bundled, cached by the browser)

| Component | License | Source |
|---|---|---|
| [Pyodide](https://pyodide.org) (Python in WebAssembly) | MPL-2.0 | cdn.jsdelivr.net |
| IfcOpenShell WebAssembly wheel | LGPL-3.0-or-later | ifcopenshell.github.io/wasm-wheels |
| numpy, shapely and other Pyodide packages | BSD / MIT style | cdn.jsdelivr.net |

## Frontend (installed with npm, bundled into the built editor)

| Library | License |
|---|---|
| [React / React DOM](https://react.dev) | MIT |
| [React Flow (@xyflow/react)](https://reactflow.dev) | MIT |
| [Lucide icons (lucide-react)](https://lucide.dev) | ISC |
| [Anthropic TypeScript SDK](https://github.com/anthropics/anthropic-sdk-typescript) (`@anthropic-ai/sdk`) | Apache-2.0 | Bundled as a separate file, loaded only when the user builds a graph with AI using their own key |
| [three.js](https://threejs.org) (3D view, loaded on demand) | MIT |
| [IFClite](https://github.com/ltplus-ag/ifc-lite) (`@ifc-lite/wasm`, the fast triangles of the 3D view, loaded on demand) | MPL-2.0 | Unmodified, bundled as separate files (JavaScript + WebAssembly). MPL-2.0 is per file: IFC Wizard's own code keeps its license; the IFClite source is at the link. Its own third-party notices ship in the npm package (`THIRD_PARTY_NOTICES.txt`). |
| [Vite](https://vitejs.dev), [Prettier](https://prettier.io), TypeScript (build only) | MIT / Apache-2.0 |

Keep this list up to date when you add a dependency. Check licenses with
`uv pip list` / `pip-licenses` and `npx license-checker --summary`.
Only add dependencies with licenses that allow commercial relicensing of
IFC Wizard (MIT, BSD, Apache-2.0, LGPL as a dynamic library). **Never add GPL code.**
