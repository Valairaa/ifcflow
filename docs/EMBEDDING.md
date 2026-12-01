# Embedding IfcFlow in another web app (e.g. bimvibe)

IfcFlow runs **completely in the user's browser**. Python, IfcOpenShell and
your graph run on the user's own computer, with WebAssembly. The website that
hosts IfcFlow only serves static files:

- **no server costs per user**: no CPU, no RAM, no queue on your server
- **every user is limited by their own hardware**, not by your server
- **models stay private**: IFC files never leave the user's computer

## 1. Build the static editor

```bash
cd frontend
npm install
npm run build        # also builds the ifcflow Python wheel
```

Copy everything in `frontend/dist/` to any static hosting, for example
`https://bimvibe.example/tools/ifcflow/`. All paths are relative, so any
sub-folder works.

## 2. Put it on your page

```html
<iframe
  id="ifcflow"
  src="https://bimvibe.example/tools/ifcflow/?host=https://bimvibe.example"
  style="width: 100%; height: 80vh; border: 0"
  allow="clipboard-write"
></iframe>
```

`?host=` switches on the messaging API and names the **only** origin
IfcFlow accepts messages from and sends messages to.

### Python scripts

| Setting | Python Script nodes |
|---|---|
| opened directly (own computer, `npm run dev`, `ifcflow serve`) | allowed (still quarantined when they come from a link or file) |
| embedded with `?host=` | **off**, unless the host adds `&scripts=on` |
| `?scripts=off` | off |
| build with `VITE_IFCFLOW_SCRIPTS=off npm run build` | **always off**; no URL can switch them on |
| `ifcflow serve --no-scripts`, `ifcflow run --no-scripts` | off |

Recommended for bimvibe: build with `VITE_IFCFLOW_SCRIPTS=off`. The engine
itself refuses the nodes (error on the node, the rest of the graph runs),
so a graph from a link or file can't get around it.

## 3. Talk to it with `postMessage`

```js
const frame = document.getElementById("ifcflow");
const ifcflow = new URL(frame.src).origin;

window.addEventListener("message", (event) => {
  if (event.origin !== ifcflow) return;
  const msg = event.data;
  switch (msg.type) {
    case "ifcflow:ready":          // engine loaded, msg.nodeCount nodes
      break;
    case "ifcflow:graph-changed":  // msg.graph: store it in your own app if you like
      break;
    case "ifcflow:run-finished":   // msg.results: status/outputs per node
      break;
    case "ifcflow:files-changed":  // msg.files: [{name, size}] in the workspace
      break;
    case "ifcflow:file":           // answer to get-file: msg.name, msg.data (ArrayBuffer)
      break;
    case "ifcflow:error":
      console.error(msg.message);
  }
});

// Give IfcFlow a model the user already opened in your app
const bytes = await (await fetch("/models/house.ifc")).arrayBuffer();
frame.contentWindow.postMessage({ type: "ifcflow:add-file", name: "house.ifc", data: bytes }, ifcflow, [bytes]);

// Load a graph, run it, fetch an export
frame.contentWindow.postMessage({ type: "ifcflow:load-graph", graph: myGraphJson }, ifcflow);
frame.contentWindow.postMessage({ type: "ifcflow:run" }, ifcflow);
frame.contentWindow.postMessage({ type: "ifcflow:get-file", name: "export.xlsx", requestId: "1" }, ifcflow);
```

| Host → IfcFlow | Fields |
|---|---|
| `ifcflow:load-graph` | `graph` (graph JSON, as in `examples/`) |
| `ifcflow:add-file` | `name`, `data` (ArrayBuffer) |
| `ifcflow:run` | – |
| `ifcflow:get-graph` | `requestId?` → answer `ifcflow:graph` |
| `ifcflow:get-file` | `name`, `requestId?` → answer `ifcflow:file` |

## 4. Content Security Policy

If your site sends a CSP header, the IfcFlow page needs:

```
script-src 'self' 'wasm-unsafe-eval' https://cdn.jsdelivr.net;
worker-src 'self' blob:;
connect-src 'self' https://cdn.jsdelivr.net https://ifcopenshell.github.io https://pypi.org https://files.pythonhosted.org;
```

## 5. Optional: host everything yourself (no third-party CDNs)

By default the browser downloads Pyodide from jsDelivr, IfcOpenShell from
`ifcopenshell.github.io` and openpyxl from PyPI. Each is downloaded once,
then the browser caches it. To serve them from your own domain, copy them
there and point IfcFlow at them when building:

```
VITE_PYODIDE_URL=https://bimvibe.example/pyodide/ \
VITE_IFCOPENSHELL_WHEEL=https://bimvibe.example/wheels/ifcopenshell-0.8.5-cp313-cp313-pyodide_2025_0_wasm32.whl \
npm run build
```

The URL parameters `?pyodide=…&ifcopenshell=…` still work, but only for
addresses on the same site as the editor (e.g. `?pyodide=/pyodide/`). A link
can never make the editor load code from another site (docs/SECURITY.md, T10).

An embedded editor (`?host=…`) keeps its own autosave for each host site, so
a host never sees what the user did in IfcFlow elsewhere (T11).

If you host the IfcOpenShell wheel yourself, you redistribute an LGPL
library: publish its license text next to it (see THIRD_PARTY_NOTICES.md).

## Licensing note

IfcFlow is AGPL-3.0-or-later. Anyone may host and embed it, as long as users can get
the source code of the exact version they use. The editor shows a "Source"
link for that (AGPL section 13). If you host a **modified** version, that
link must point to *your* modified source. A commercial license removes
these obligations, see the [README](../README.md#license).
