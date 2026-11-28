// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// The editor: toolbar + canvas + quick search.
//
// Interaction design follows the well-known workflow of visual programming
// tools such as Grasshopper (only the *behaviour*; no names, icons or artwork
// are copied, see docs/ARCHITECTURE.md "Legal notes"):
//
//   * double-click on the canvas        -> quick search, add a node there
//   * drag a wire into empty space      -> quick search, new node gets connected
//   * new wire into an input            -> replaces the old wire (Shift keeps both)
//   * every change recomputes the graph -> "Auto-run" (can be switched off)
//   * header colour shows the state     -> grey ok, orange skipped, red error
//   * left-drag on canvas = select box, right/middle drag = pan, wheel = zoom
import {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  applyEdgeChanges,
  applyNodeChanges,
  useReactFlow,
  type Connection,
  type Edge,
  type EdgeChange,
  type IsValidConnection,
  type NodeChange,
  type OnConnectEnd,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { edgeFromPorts, fromGraphJson, isCompatible, toGraphJson, type FlowNode } from "./api";
import { EditorContext } from "./components/EditorContext";
import FilesPanel from "./components/FilesPanel";
import { downloadFile } from "./download";
import { createEngine, type WorkspaceFile } from "./engine";
import FlowNodeView from "./components/FlowNode";
import NodeSearch, { firstCompatiblePort, type WireFilter } from "./components/NodeSearch";
import { detectLanguage, languages, type Language, type TranslationKey } from "./i18n";
import type { GraphJson, NodeResultJson, NodeSpec, PortSpec } from "./types";
import { useHistory } from "./useHistory";

// Python runs in the browser by default (see engine/index.ts). Progress
// messages while it starts are shown in the toolbar.
let reportProgress: (text: string) => void = () => undefined;
const engine = createEngine((text) => reportProgress(text));
const nodeTypes = { ifc: FlowNodeView };
const AUTO_RUN_DELAY_MS = 300;

type Snapshot = { nodes: FlowNode[]; edges: Edge[] };

interface SearchState {
  screen: { x: number; y: number };
  flow: { x: number; y: number };
  filter: WireFilter | null;
  fromNode?: string;
  fromPort?: string;
}

const newId = () => `n${Math.random().toString(36).slice(2, 9)}`;

function Editor() {
  // --- State ------------------------------------------------------------------
  const [lang, setLang] = useState<Language>(detectLanguage);
  const t = (key: TranslationKey) => languages[lang][key];
  const [specs, setSpecs] = useState<NodeSpec[]>([]);
  const specMap = useMemo(() => new Map(specs.map((s) => [s.type_id, s])), [specs]);
  const [nodes, setNodes] = useState<FlowNode[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [results, setResults] = useState<Record<string, NodeResultJson>>({});
  const [autoRun, setAutoRun] = useState(true);
  const [running, setRunning] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  reportProgress = setMessage;
  const [search, setSearch] = useState<SearchState | null>(null);
  const [files, setFiles] = useState<WorkspaceFile[]>([]);

  const { screenToFlowPosition } = useReactFlow();
  const { snapshot: pushHistory, undo, redo } = useHistory<Snapshot>();
  const shiftDown = useRef(false);
  const clipboard = useRef<Snapshot | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const runCounter = useRef(0);

  // Always-current copy of the graph for callbacks (avoids stale closures).
  const current = useRef<Snapshot>({ nodes, edges });
  current.current = { nodes, edges };
  const remember = useCallback(() => pushHistory(current.current), [pushHistory]);

  // --- Workspace files ------------------------------------------------------------
  const refreshFiles = useCallback(async () => {
    try {
      setFiles(await engine.listFiles());
    } catch {
      // engine not ready yet: the list is refreshed after the next run
    }
  }, []);

  // --- Load the node library from the engine -------------------------------------
  useEffect(() => {
    engine
      .listNodes()
      .then((list) => {
        setSpecs(list);
        setMessage(null);
        void refreshFiles();
      })
      .catch((err) =>
        setMessage(`${languages[detectLanguage()].backendDown} (${err.message ?? err})`),
      );
  }, [refreshFiles]);

  // --- Running ------------------------------------------------------------------
  const runNow = useCallback(async () => {
    const id = ++runCounter.current;
    setRunning(true);
    try {
      const res = await engine.run(toGraphJson(current.current.nodes, current.current.edges));
      if (id === runCounter.current) {
        setResults(res);
        setMessage(null);
      }
    } catch (err) {
      if (id === runCounter.current) setMessage(err instanceof Error ? err.message : String(err));
    } finally {
      if (id === runCounter.current) setRunning(false);
      void refreshFiles(); // export nodes may have written new files
    }
  }, [refreshFiles]);

  // Only things that change the result trigger a run (not moving or selecting nodes).
  const runKey = useMemo(
    () =>
      JSON.stringify([
        nodes.map((n) => [n.id, n.data.spec.type_id, n.data.values, n.data.enabled]),
        edges.map((e) => e.id),
      ]),
    [nodes, edges],
  );
  useEffect(() => {
    if (!autoRun || specs.length === 0) return;
    const timer = setTimeout(runNow, AUTO_RUN_DELAY_MS);
    return () => clearTimeout(timer);
  }, [runKey, autoRun, specs.length, runNow]);

  // --- Canvas events --------------------------------------------------------------
  const onNodesChange = useCallback(
    (changes: NodeChange<FlowNode>[]) => {
      if (changes.some((c) => c.type === "remove")) remember();
      setNodes((ns) => applyNodeChanges(changes, ns));
    },
    [remember],
  );

  const onEdgesChange = useCallback(
    (changes: EdgeChange[]) => {
      if (changes.some((c) => c.type === "remove")) remember();
      setEdges((es) => applyEdgeChanges(changes, es));
    },
    [remember],
  );

  const findPort = useCallback(
    (nodeId: string, port: string | null | undefined, side: "inputs" | "outputs") =>
      current.current.nodes
        .find((n) => n.id === nodeId)
        ?.data.spec[side].find((p) => p.name === port),
    [],
  );

  // Only allow wires between compatible types (same rule as the Python engine).
  const isValidConnection: IsValidConnection = useCallback(
    (c) => {
      if (c.source === c.target) return false;
      const out = findPort(c.source, c.sourceHandle, "outputs");
      const inp = findPort(c.target, c.targetHandle, "inputs");
      return Boolean(out && inp && isCompatible(out.type, inp.type));
    },
    [findPort],
  );

  const connect = useCallback(
    (
      source: string,
      sourcePort: string,
      target: string,
      targetPort: string,
      extraNodes: FlowNode[] = [],
    ) => {
      const edge = edgeFromPorts(source, sourcePort, target, targetPort, specMap, [
        ...current.current.nodes,
        ...extraNodes,
      ]);
      setEdges((es) => {
        // Like Grasshopper: a new wire replaces the old one, unless Shift is held.
        const kept = shiftDown.current
          ? es
          : es.filter((e) => !(e.target === target && e.targetHandle === targetPort));
        return kept.some((e) => e.id === edge.id) ? kept : [...kept, edge];
      });
    },
    [specMap],
  );

  const onConnect = useCallback(
    (c: Connection) => {
      if (!c.sourceHandle || !c.targetHandle) return;
      remember();
      connect(c.source, c.sourceHandle, c.target, c.targetHandle);
    },
    [remember, connect],
  );

  // Wire dropped on empty canvas -> open the search, filtered to compatible nodes.
  const onConnectEnd: OnConnectEnd = useCallback(
    (event, state) => {
      if (state.isValid || !state.fromHandle?.id) return;
      if (!(event.target as HTMLElement).classList.contains("react-flow__pane")) return;
      const point = "changedTouches" in event ? event.changedTouches[0] : event;
      const handle = state.fromHandle;
      const side = handle.type === "source" ? "outputs" : "inputs";
      const port: PortSpec | undefined = findPort(handle.nodeId, handle.id, side);
      if (!port) return;
      setSearch({
        screen: { x: point.clientX, y: point.clientY },
        flow: screenToFlowPosition({ x: point.clientX, y: point.clientY }),
        filter: { portType: port.type, from: handle.type },
        fromNode: handle.nodeId,
        fromPort: handle.id ?? undefined,
      });
    },
    [findPort, screenToFlowPosition],
  );

  const onDoubleClick = (e: React.MouseEvent) => {
    if (!(e.target as HTMLElement).classList.contains("react-flow__pane")) return;
    setSearch({
      screen: { x: e.clientX, y: e.clientY },
      flow: screenToFlowPosition({ x: e.clientX, y: e.clientY }),
      filter: null,
    });
  };

  // --- Editing ----------------------------------------------------------------------
  const addNode = (spec: NodeSpec) => {
    if (!search) return;
    remember();
    const node: FlowNode = {
      id: newId(),
      type: "ifc",
      position: search.flow,
      selected: true,
      data: { spec, values: {}, enabled: true },
    };
    setNodes((ns) => [...ns.map((n) => ({ ...n, selected: false })), node]);
    // Opened from a wire? Then connect the new node to it.
    const { filter, fromNode, fromPort } = search;
    if (filter && fromNode && fromPort) {
      const port = firstCompatiblePort(spec, filter);
      if (port && filter.from === "source") connect(fromNode, fromPort, node.id, port, [node]);
      if (port && filter.from === "target") connect(node.id, port, fromNode, fromPort, [node]);
    }
    setSearch(null);
  };

  const setValue = useCallback(
    (nodeId: string, port: string, value: unknown) => {
      remember();
      setNodes((ns) =>
        ns.map((n) =>
          n.id === nodeId
            ? { ...n, data: { ...n.data, values: { ...n.data.values, [port]: value } } }
            : n,
        ),
      );
    },
    [remember],
  );

  const restore = (state: Snapshot | undefined) => {
    if (!state) return;
    setNodes(state.nodes);
    setEdges(state.edges);
  };

  const toggleEnabled = () => {
    remember();
    setNodes((ns) =>
      ns.map((n) => (n.selected ? { ...n, data: { ...n.data, enabled: !n.data.enabled } } : n)),
    );
  };

  const copy = () => {
    const picked = nodes.filter((n) => n.selected);
    const ids = new Set(picked.map((n) => n.id));
    clipboard.current = {
      nodes: picked,
      edges: edges.filter((e) => ids.has(e.source) && ids.has(e.target)),
    };
  };

  const paste = () => {
    const clip = clipboard.current;
    if (!clip || clip.nodes.length === 0) return;
    remember();
    const idMap = new Map<string, string>();
    const pasted: FlowNode[] = clip.nodes.map((n) => {
      const id = newId();
      idMap.set(n.id, id);
      const position = { x: n.position.x + 40, y: n.position.y + 40 };
      return {
        ...n,
        id,
        position,
        selected: true,
        data: { ...n.data, values: { ...n.data.values } },
      };
    });
    const pastedEdges = clip.edges.map((e) =>
      edgeFromPorts(
        idMap.get(e.source)!,
        e.sourceHandle!,
        idMap.get(e.target)!,
        e.targetHandle!,
        specMap,
        pasted,
      ),
    );
    setNodes((ns) => [...ns.map((n) => ({ ...n, selected: false })), ...pasted]);
    setEdges((es) => [...es, ...pastedEdges]);
    clipboard.current = { nodes: pasted, edges: pastedEdges }; // next paste goes further
  };

  // --- Files -------------------------------------------------------------------------
  const save = () => {
    downloadFile("graph.ifcflow.json", stableJson(toGraphJson(nodes, edges)), "application/json");
  };

  const openFile = async (file: File) => {
    try {
      const graph = JSON.parse(await file.text()) as GraphJson;
      if (!looksLikeGraph(graph)) throw new Error(`${file.name}: not an IfcFlow graph`);
      const loaded = fromGraphJson(graph, specMap);
      remember();
      setNodes(loaded.nodes);
      setEdges(loaded.edges);
      setMessage(
        loaded.missing.length ? `${t("missingNodes")} ${loaded.missing.join(", ")}` : null,
      );
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err));
    }
  };

  /**
   * Files dropped or chosen by the user. IfcFlow graphs are opened, everything
   * else (IFC, Excel, CSV, PDF, ...) goes into the workspace for the nodes.
   */
  const uploadFiles = async (list: FileList | File[]) => {
    const stored: string[] = [];
    for (const file of Array.from(list)) {
      if (file.name.endsWith(".json") && looksLikeGraph(await readJson(file))) {
        await openFile(file);
        continue;
      }
      await engine.writeFile(file.name, new Uint8Array(await file.arrayBuffer()));
      stored.push(file.name);
    }
    if (stored.length) {
      setMessage(`${t("uploaded")}: ${stored.join(", ")}`);
      await refreshFiles();
      void runNow(); // a new version of an input file may change the result
    }
  };

  const downloadWorkspaceFile = async (name: string) => {
    try {
      downloadFile(name, await engine.readFile(name));
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err));
    }
  };

  const deleteWorkspaceFile = async (name: string) => {
    await engine.deleteFile(name);
    await refreshFiles();
  };

  // --- Keyboard shortcuts ----------------------------------------------------------------
  const onKey = useRef<(e: KeyboardEvent) => void>(() => undefined);
  onKey.current = (e: KeyboardEvent) => {
    shiftDown.current = e.shiftKey;
    if (e.type !== "keydown") return;
    const typing = (e.target as HTMLElement).closest("input, textarea, select");
    const mod = e.ctrlKey || e.metaKey;
    const key = e.key.toLowerCase();
    if (mod && key === "s") {
      e.preventDefault();
      save();
    }
    if (typing) return; // let text fields handle their own keys
    if (mod && key === "z" && !e.shiftKey) restore(undo(current.current));
    else if (mod && (key === "y" || (key === "z" && e.shiftKey))) restore(redo(current.current));
    else if (mod && key === "e") toggleEnabled();
    else if (mod && key === "c") copy();
    else if (mod && key === "v") paste();
    else if (mod && key === "o") fileInput.current?.click();
    else if (e.key === "F1") {
      const url = nodes.find((n) => n.selected)?.data.spec.docs_url;
      if (url) window.open(url, "_blank", "noopener");
    } else return;
    e.preventDefault();
  };
  useEffect(() => {
    const handler = (e: KeyboardEvent) => onKey.current(e);
    window.addEventListener("keydown", handler);
    window.addEventListener("keyup", handler);
    return () => {
      window.removeEventListener("keydown", handler);
      window.removeEventListener("keyup", handler);
    };
  }, []);

  // --- Context for the nodes ---------------------------------------------------------------
  const connectedInputs = useMemo(() => {
    const map = new Map<string, Set<string>>();
    for (const e of edges) {
      if (!map.has(e.target)) map.set(e.target, new Set());
      if (e.targetHandle) map.get(e.target)!.add(e.targetHandle);
    }
    return map;
  }, [edges]);
  const fileNames = useMemo(() => files.map((f) => f.name), [files]);
  const context = useMemo(
    () => ({ setValue, connectedInputs, results, files: fileNames }),
    [setValue, connectedInputs, results, fileNames],
  );

  // --- Render ------------------------------------------------------------------------------
  return (
    <EditorContext.Provider value={context}>
      <div className="app">
        <header className="toolbar">
          <strong className="logo">IfcFlow</strong>
          <button onClick={runNow} disabled={specs.length === 0}>
            ▶ {t("run")}
          </button>
          <label>
            <input
              type="checkbox"
              checked={autoRun}
              onChange={(e) => setAutoRun(e.target.checked)}
            />
            {t("autoRun")}
          </label>
          <button onClick={() => restore(undo(current.current))}>↶ {t("undo")}</button>
          <button onClick={() => restore(redo(current.current))}>↷ {t("redo")}</button>
          <button onClick={save}>{t("save")}</button>
          <button onClick={() => fileInput.current?.click()}>{t("open")}</button>
          <input
            ref={fileInput}
            type="file"
            accept=".json"
            hidden
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) void openFile(file);
              e.target.value = "";
            }}
          />
          <select
            value={lang}
            onChange={(e) => {
              const next = e.target.value as Language;
              setLang(next);
              localStorage.setItem("ifcflow.lang", next);
            }}
          >
            <option value="de">DE</option>
            <option value="en">EN</option>
            <option value="fr">FR</option>
          </select>
          <span className="status">
            {running ? t("running") : (message ?? `${specs.length} ${t("nodesLoaded")}`)}
          </span>
        </header>

        <div className="workspace-row">
          <main
            className="canvas"
            onDoubleClick={onDoubleClick}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (e.dataTransfer.files.length) void uploadFiles(e.dataTransfer.files);
            }}
          >
            <ReactFlow
              nodes={nodes}
              edges={edges}
              nodeTypes={nodeTypes}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onConnect={onConnect}
              onConnectEnd={onConnectEnd}
              isValidConnection={isValidConnection}
              onNodeDragStart={remember}
              onPaneContextMenu={(e) => e.preventDefault()}
              zoomOnDoubleClick={false}
              panOnDrag={[1, 2]}
              selectionOnDrag
              deleteKeyCode={["Backspace", "Delete"]}
              minZoom={0.1}
              fitView
            >
              <Background variant={BackgroundVariant.Dots} gap={16} />
              <Controls />
              <MiniMap pannable zoomable />
            </ReactFlow>
            {nodes.length === 0 && <div className="empty-hint">{t("emptyHint")}</div>}
            {search && (
              <NodeSearch
                specs={specs}
                screenPosition={search.screen}
                filter={search.filter}
                placeholder={t("searchPlaceholder")}
                noResults={t("noResults")}
                onPick={addNode}
                onClose={() => setSearch(null)}
              />
            )}
          </main>
          <FilesPanel
            files={files}
            labels={{
              files: t("files"),
              upload: t("upload"),
              download: t("download"),
              remove: t("remove"),
              dropHint: t("dropHint"),
            }}
            onUpload={(list) => void uploadFiles(list)}
            onDownload={(name) => void downloadWorkspaceFile(name)}
            onDelete={(name) => void deleteWorkspaceFile(name)}
          />
        </div>
        {/* Suggestions for every file-path input of the nodes */}
        <datalist id="ifcflow-files">
          {fileNames.map((name) => (
            <option key={name} value={name} />
          ))}
        </datalist>

        <footer className="help">
          <strong>{t("help")}:</strong> {t("shortcuts")}
        </footer>
      </div>
    </EditorContext.Provider>
  );
}

function looksLikeGraph(data: unknown): data is GraphJson {
  const graph = data as GraphJson | null;
  return Boolean(graph && Array.isArray(graph.nodes) && Array.isArray(graph.edges));
}

async function readJson(file: File): Promise<unknown> {
  try {
    return JSON.parse(await file.text());
  } catch {
    return null;
  }
}

/** JSON with sorted keys and 2-space indent, matching Graph.save() in Python (clean Git diffs). */
function stableJson(value: unknown): string {
  const sortKeys = (_key: string, v: unknown) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)))
      : v;
  return `${JSON.stringify(value, sortKeys, 2)}\n`;
}

export default function App() {
  return (
    <ReactFlowProvider>
      <Editor />
    </ReactFlowProvider>
  );
}
