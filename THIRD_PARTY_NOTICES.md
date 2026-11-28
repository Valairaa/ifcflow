# Third-party notices

IfcFlow uses these libraries. Each one keeps its own license. IfcFlow only
uses them as dependencies and contains **no copied code** from them.

## Python (installed with pip, not bundled)

| Library | License | Note |
|---|---|---|
| [IfcOpenShell](https://ifcopenshell.org) | LGPL-3.0-or-later | Imported as a library. If you ship IfcOpenShell inside an installer or bundle (e.g. Pyodide/WebAssembly), include the LGPL text and let users replace it with their own build. |
| [FastAPI](https://fastapi.tiangolo.com) | MIT | optional, `server` extra |
| [Uvicorn](https://www.uvicorn.org) | BSD-3-Clause | optional, `server` extra |

## Frontend (installed with npm, bundled into the built editor)

| Library | License |
|---|---|
| [React / React DOM](https://react.dev) | MIT |
| [React Flow (@xyflow/react)](https://reactflow.dev) | MIT |
| [Vite](https://vitejs.dev) (build only) | MIT |

Keep this list up to date when you add a dependency. Check licenses with
`uv pip list` / `pip-licenses` and `npx license-checker --summary`.
Only add dependencies with licenses that allow commercial relicensing of
IfcFlow (MIT, BSD, Apache-2.0, LGPL as a dynamic library). **Never add GPL code.**
