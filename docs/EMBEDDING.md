# Embedding IFC Wizard in another web app (e.g. bimvibe)

IFC Wizard runs **completely in the user's browser**. Python, IfcOpenShell and
your graph run on the user's own computer, with WebAssembly. The website that
hosts IFC Wizard only serves static files:

- **no server costs per user**: no CPU, no RAM, no queue on your server
- **every user is limited by their own hardware**, not by your server
- **models stay private**: IFC files never leave the user's computer

## 1. Build the static editor

```bash
cd frontend
npm install
npm run build        # also builds the ifcwizard Python wheel
```

Copy everything in `frontend/dist/` to any static hosting, for example
`https://bimvibe.example/tools/ifcwizard/`. All paths are relative, so any
sub-folder works.

## 2. Put it on your page

```html
<iframe
  id="ifcwizard"
  src="https://bimvibe.example/tools/ifcwizard/?host=https://bimvibe.example"
  style="width: 100%; height: 80vh; border: 0"
  allow="clipboard-write"
></iframe>
```

`?host=` switches on the messaging API and names the **only** origin
IFC Wizard accepts messages from and sends messages to.

### Python scripts

| Setting | Python Script nodes |
|---|---|
| opened directly (own computer, `npm run dev`, `ifcwizard serve`) | allowed (still quarantined when they come from a link or file) |
| embedded with `?host=` | **off**, unless the host adds `&scripts=on` |
| `?scripts=off` | off |
| build with `VITE_IFCWIZARD_SCRIPTS=off npm run build` | **always off**; no URL can switch them on |
| `ifcwizard serve --no-scripts`, `ifcwizard run --no-scripts` | off |

Recommended for bimvibe: build with `VITE_IFCWIZARD_SCRIPTS=off`. The engine
itself refuses the nodes (error on the node, the rest of the graph runs),
so a graph from a link or file can't get around it.

## 3. Talk to it with `postMessage`

```js
const frame = document.getElementById("ifcwizard");
const ifcwizard = new URL(frame.src).origin;

window.addEventListener("message", (event) => {
  if (event.origin !== ifcwizard) return;
  const msg = event.data;
  switch (msg.type) {
    case "ifcwizard:ready":          // engine loaded, msg.nodeCount nodes
      break;
    case "ifcwizard:graph-changed":  // msg.graph: store it in your own app if you like
      break;
    case "ifcwizard:run-finished":   // msg.results: status/outputs per node
      break;
    case "ifcwizard:files-changed":  // msg.files: [{name, size}] in the workspace
      break;
    case "ifcwizard:file":           // answer to get-file: msg.name, msg.data (ArrayBuffer)
      break;
    case "ifcwizard:error":
      console.error(msg.message);
  }
});

// Give IFC Wizard a model the user already opened in your app
const bytes = await (await fetch("/models/house.ifc")).arrayBuffer();
frame.contentWindow.postMessage({ type: "ifcwizard:add-file", name: "house.ifc", data: bytes }, ifcwizard, [bytes]);

// Load a graph, run it, fetch an export
frame.contentWindow.postMessage({ type: "ifcwizard:load-graph", graph: myGraphJson }, ifcwizard);
frame.contentWindow.postMessage({ type: "ifcwizard:run" }, ifcwizard);
frame.contentWindow.postMessage({ type: "ifcwizard:get-file", name: "export.xlsx", requestId: "1" }, ifcwizard);
```

| Host → IFC Wizard | Fields |
|---|---|
| `ifcwizard:load-graph` | `graph` (graph JSON, as in `examples/`) |
| `ifcwizard:add-file` | `name`, `data` (ArrayBuffer) |
| `ifcwizard:run` | – |
| `ifcwizard:get-graph` | `requestId?` → answer `ifcwizard:graph` |
| `ifcwizard:get-file` | `name`, `requestId?` → answer `ifcwizard:file` |

## 4. Big models and the 3D view

The 3D view computes its triangles with IFClite (WebAssembly, served from the
editor's own folder, about 2.4 MB gzip, loaded when the 3D view is first
used). Measured with a 132 MB IFC4 model (6 800 elements) in an embedded
editor: the model is visible in 3D about 3 s after `ifcwizard:add-file`
(IFClite works in its own worker), the nodes are ready after about 15 s
(IfcOpenShell opening the model in parallel). The nodes always compute with IfcOpenShell; users can
switch the view to "Exact" (IfcOpenShell triangles, much slower for big models).

Limits come from the user's computer, not from your server:

- **Memory**: a 132 MB model needs about 2 GB in the tab (IfcOpenShell's
  model, IFClite, the 3D buffers). Fine on desktops and laptops; phones and
  small tablets may close the tab for models of that size.
- **First visit**: about 40 MB of downloads (Pyodide, IfcOpenShell, IFClite),
  then cached by the browser.
- After nodes changed the geometry (e.g. removed elements), Python writes the
  model as IFC text for the view: a few seconds more for big models.

## 5. Content Security Policy

If your site sends a CSP header, the IFC Wizard page needs:

```
script-src 'self' 'wasm-unsafe-eval' https://cdn.jsdelivr.net;
worker-src 'self' blob:;
connect-src 'self' https://cdn.jsdelivr.net https://ifcopenshell.github.io https://pypi.org https://files.pythonhosted.org;
```

IFClite needs nothing more: `'wasm-unsafe-eval'` is already there for
Pyodide and its `.wasm` comes from `'self'`. Tested with exactly this header
(plus `default-src 'self'`) on the editor and the host page on another origin.

## 6. Optional: host everything yourself (no third-party CDNs)

By default the browser downloads Pyodide from jsDelivr, IfcOpenShell from
`ifcopenshell.github.io` and openpyxl from PyPI. Each is downloaded once,
then the browser caches it. To serve them from your own domain, copy them
there and point IFC Wizard at them when building:

```
VITE_PYODIDE_URL=https://bimvibe.example/pyodide/ \
VITE_IFCOPENSHELL_WHEEL=https://bimvibe.example/wheels/ifcopenshell-0.8.5-cp313-cp313-pyodide_2025_0_wasm32.whl \
npm run build
```

The URL parameters `?pyodide=…&ifcopenshell=…` still work, but only for
addresses on the same site as the editor (e.g. `?pyodide=/pyodide/`). A link
can never make the editor load code from another site (docs/SECURITY.md, T10).

An embedded editor (`?host=…`) keeps its own autosave for each host site, so
a host never sees what the user did in IFC Wizard elsewhere (T11).

If you host the IfcOpenShell wheel yourself, you redistribute an LGPL
library: publish its license text next to it (see THIRD_PARTY_NOTICES.md).

## Licensing note

IFC Wizard is AGPL-3.0-or-later. Anyone may host and embed it, as long as users can get
the source code of the exact version they use. The editor shows a "Source"
link for that (AGPL section 13). If you host a **modified** version, that
link must point to *your* modified source. A commercial license removes
these obligations, see the [README](../README.md#license).
