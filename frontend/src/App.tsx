// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The editor: title bar, tool library (left), canvas, info + files (right).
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
  type FitViewOptions,
  type IsValidConnection,
  type NodeChange,
  type OnConnectEnd,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { edgeFromPorts, fromGraphJson, isCompatible, toGraphJson, type FlowNode } from "./api";
import { EditorContext } from "./components/EditorContext";
import FilesPanel from "./components/FilesPanel";
import Inspector, { type InspectorPage } from "./components/Inspector";
import Library, { DRAG_TYPE } from "./components/Library";
import MoreMenu from "./components/MoreMenu";
import StartScreen from "./components/StartScreen";
import Wizard, { SAMPLE_BUILDING } from "./components/Wizard";
import { buildRecipeGraph, fillModel, type Answers, type Recipe } from "./recipes";
import sampleBuildingUrl from "../../examples/sample_building.ifc?url";
import { SAMPLE_MODEL, type Example } from "./examples";
import {
  Code2,
  Wand2,
  Download,
  FilePlus,
  Link2,
  LoaderCircle,
  PanelLeft,
  PanelRight,
  Play,
  Redo2,
  Search,
  ShieldAlert,
  Lock,
  Monitor,
  FileCheck,
  Eye,
  X,
  Box,
  Columns2,
  LayoutGrid,
  Workflow,
  BookOpenText,
  Moon,
  Sun,
  Undo2,
  Upload,
  Dices,
} from "lucide-react";
import { downloadFile } from "./download";
import { looksLikeTable, parseTsv, rowsFromMatrix } from "./tsv";
import { listenToHost, notifyHost, type EmbedHandlers } from "./embed";
import packageInfo from "../package.json";
import {
  createShareLink,
  loadAutosave,
  looksLikeGraph,
  readGraphFromLink,
  saveAutosave,
  withNewIds,
} from "./graphTransfer";
import { createEngine, scriptsAllowed, type WorkspaceFile } from "./engine";
import FlowNodeView from "./components/FlowNode";
import FrameView, {
  FRAME_COLORS,
  FRAME_PREFIX,
  FrameContext,
  flowToFrame,
  frameToFlow,
  type Frame,
  type FrameFlowNode,
} from "./components/FrameNode";
import NodeSearch, { firstCompatiblePort, type WireFilter } from "./components/NodeSearch";
import {
  beforeSteps,
  loadRelated,
  nextSteps,
  presetValues,
  upstreamSource,
  type NextStep,
  type Related,
} from "./guide";
import StoryView, { storyOrder } from "./components/StoryView";
import Landscape, { MissionBanner } from "./components/Landscape";
import {
  isSolved,
  loadProgress,
  MISSION_ORDER,
  MISSIONS,
  missionGraph,
  saveProgress,
} from "./missions";
import { detectLanguage, languages, type Language, type TranslationKey } from "./i18n";
import { categoryName, domainName, moduleName } from "./i18n/catalog";
import { nodeDescription, nodeLabel, portLabel } from "./i18n/nodes";
import { advancedPath, groupOf, isAdvanced, type LibraryBranch, type Mode } from "./library";
import type { GraphJson, NodeResultJson, NodeSpec, PortSpec } from "./types";
import { useHistory } from "./useHistory";
import { SAMPLE_SIZES, modelPaths, useSample } from "./useSample";
import { applyTheme, currentTheme, savedTheme, type ThemeChoice } from "./theme";
import Workspace from "./components/Workspace";
import {
  count3d,
  hasStory,
  loadLayout,
  matchPreset,
  panes,
  preset,
  saveLayout,
  withNodes,
  type LayoutNode,
  type Preset,
} from "./layout";
import type { ColoringJson, ElementInfo, SceneData, SceneModel } from "./types";
import type { ColorMap, Picked } from "./viewer/SceneView";
import { vectorPreview } from "./viewer/vectors";

// three.js is big: the 3D view is only loaded when it is shown.
const Viewer3D = lazy(() => import("./components/Viewer3D"));

// Python runs in the browser by default (see engine/index.ts). Progress
// messages while it starts are shown in the toolbar.
let reportProgress: (text: string) => void = () => undefined;
const engine = createEngine((text) => reportProgress(text));
const nodeTypes = { ifc: FlowNodeView, frame: FrameView };
const AUTO_RUN_DELAY_MS = 300;
const AUTOSAVE_DELAY_MS = 500;
// Change this if you host a modified version: it must link to YOUR source code.
// The Pages build sets VITE_SOURCE_URL to the exact commit (.github/workflows/pages.yml).
const SOURCE_URL = import.meta.env.VITE_SOURCE_URL ?? "https://github.com/Valairaa/ifcwizard";
const MAX_LINK_LENGTH = 8000; // longer links may be cut by chat or mail programs

type Snapshot = { nodes: FlowNode[]; edges: Edge[]; frames: Frame[] };

interface SearchState {
  /** null = spotlight in the middle (⌘K) */
  screen: { x: number; y: number } | null;
  flow: { x: number; y: number };
  filter: WireFilter | null;
  fromNode?: string;
  fromPort?: string;
}

const newId = () => `n${Math.random().toString(36).slice(2, 9)}`;

/**
 * Disable nodes that run user code (Python Script) and mark them for review.
 * Security: a shared graph must never run code before the user has seen it.
 */
function quarantine(nodes: FlowNode[]): FlowNode[] {
  return nodes.map((n) =>
    n.data.spec.runs_code ? { ...n, data: { ...n.data, enabled: false, quarantined: true } } : n,
  );
}

function Editor() {
  // --- State ------------------------------------------------------------------
  const [lang, setLang] = useState<Language>(detectLanguage);
  // Beginners start in simple mode; the choice is remembered in this browser.
  const [mode, setMode] = useState<Mode>(() =>
    localStorage.getItem("ifcwizard.mode") === "pro" ? "pro" : "simple",
  );
  const changeMode = (next: Mode) => {
    setMode(next);
    localStorage.setItem("ifcwizard.mode", next);
  };
  const t = (key: TranslationKey) => languages[lang][key];
  const [specs, setSpecs] = useState<NodeSpec[]>([]);
  const specMap = useMemo(() => new Map(specs.map((s) => [s.type_id, s])), [specs]);
  // which nodes fit before and after each node (wheels/related.json, see guide.ts)
  const [related, setRelated] = useState<Related>({});
  useEffect(() => void loadRelated().then(setRelated), []);
  const [nodes, setNodes] = useState<FlowNode[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [results, setResults] = useState<Record<string, NodeResultJson>>({});
  const [autoRun, setAutoRun] = useState(true);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [learnOpen, setLearnOpen] = useState(false); // the learning landscape (missions)
  const [missionsDone, setMissionsDone] = useState<string[]>(loadProgress);
  const [mission, setMission] = useState<{ id: string; solved: boolean } | null>(null);
  const [running, setRunning] = useState(false);
  const [runningNode, setRunningNode] = useState<string | null>(null);
  const runningNodeRef = useRef(runningNode);
  runningNodeRef.current = runningNode;
  // Python crashed at this node ("" if unknown) and was started again.
  const [crash, setCrash] = useState<string | null>(null);
  // A crashed run is repeated once in the new Python: in WebKit, OpenCascade's booleans
  // crash after about 20 in one Python (the browser's stack), a fresh one gets through.
  // If it crashes again, auto-run pauses, or the same step would crash it again and again.
  const crashes = useRef(0); // in a row, for the run the user started
  const repeating = useRef(false);
  const runNowRef = useRef<() => Promise<void>>(async () => undefined);
  useEffect(() => {
    engine.onNodeStarted = setRunningNode;
    engine.onCrashed = () => {
      crashes.current += 1;
      setEngineReady(false);
      setCrash(runningNodeRef.current ?? "");
      if (crashes.current > 1) setAutoRun(false);
    };
    engine.onRestarted = () => {
      setEngineReady(true);
      if (crashes.current !== 1) return;
      console.warn("Python crashed and was restarted: running again");
      repeating.current = true;
      void runNowRef.current();
    };
  }, []);
  const [message, setMessage] = useState<string | null>(null);
  // false while Python starts in the browser (5-8 s): nodes can be placed, runs wait
  const [engineReady, setEngineReady] = useState(false);
  reportProgress = setMessage;
  const [search, setSearch] = useState<SearchState | null>(null);
  const [files, setFiles] = useState<WorkspaceFile[]>([]);
  // Sidebars: shown by default, the choice is remembered in this browser.
  const [showLibrary, setShowLibrary] = useState(
    () => localStorage.getItem("ifcwizard.library") !== "hidden",
  );
  const [showInspector, setShowInspector] = useState(
    () => localStorage.getItem("ifcwizard.inspector") !== "hidden",
  );
  const [inspectorPage, setInspectorPage] = useState<InspectorPage>("info");
  const [theme, setTheme] = useState<ThemeChoice>(savedTheme);
  // Views (like Blender's areas / Rhino's viewports): split, close, maximise, see layout.ts.
  const [workspace, setWorkspace] = useState<LayoutNode>(loadLayout);
  const changeWorkspace = useCallback((next: LayoutNode) => {
    setWorkspace(next);
    saveLayout(next);
  }, []);
  const [maximized, setMaximized] = useState<string | null>(null);
  const [scene, setScene] = useState<SceneData | null>(null);
  const [sceneBusy, setSceneBusy] = useState(false);
  // Elements done / in total while a big model is computed for 3D (null: no count yet).
  const [sceneProgress, setSceneProgress] = useState<[number, number] | null>(null);
  // 3D triangles: IFClite (fast, for viewing) or IfcOpenShell (exact, slower).
  const [exact3d, setExact3d] = useState(
    () => localStorage.getItem("ifcwizard.view3d") === "exact",
  );
  // Elements picked in 3D (Shift / Cmd click adds); the last one is shown in the info panel.
  const [picks, setPicks] = useState<Picked[]>([]);
  const picked = picks.length ? picks[picks.length - 1] : null;
  // Elements to show in orange and zoom to (a row of the clash list, ...); token = new request
  const [focus, setFocus] = useState<{ ids: string[]; token: number } | null>(null);
  const setPicked = useCallback((next: Picked | null, add = false) => {
    setPicks((current) => {
      if (!next) return add ? current : [];
      if (!add) return [next];
      const same = (p: Picked) => p.model === next.model && p.element.id === next.element.id;
      return current.some(same) ? current.filter((p) => !same(p)) : [...current, next];
    });
    setFocus(null);
  }, []);
  const [pickedInfo, setPickedInfo] = useState<ElementInfo | null>(null);
  // Model buffers by version: every 3D view (and a view opened later) uses the same ones.
  const modelCache = useRef(new Map<string, SceneModel>());
  const changeTheme = (choice: ThemeChoice) => {
    applyTheme(choice);
    setTheme(choice);
  };
  const toggleSidebar = (name: "library" | "inspector", visible: boolean) => {
    (name === "library" ? setShowLibrary : setShowInspector)(visible);
    localStorage.setItem(`ifcwizard.${name}`, visible ? "shown" : "hidden");
  };

  const { screenToFlowPosition, fitView } = useReactFlow();
  const { snapshot: pushHistory, undo, redo } = useHistory<Snapshot>();
  const shiftDown = useRef(false);
  // Is the node editor "active" (pointer over it, or last click in it)? Ctrl+A only works there.
  const overCanvas = useRef(false);
  const clickedCanvas = useRef(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const canvasRef = useRef<HTMLElement>(null);
  const runCounter = useRef(0);

  // Always-current copy of the graph for callbacks (avoids stale closures).
  // Frames around node groups (title, colour); moving one moves the nodes inside.
  // Kept as React Flow nodes (stable objects; rebuilding them on every render
  // would make React Flow measure them again and again).
  const [frameNodes, setFrameNodes] = useState<FrameFlowNode[]>([]);
  const frames = useMemo(() => frameNodes.map(flowToFrame), [frameNodes]);
  const setFrames = useCallback(
    (next: Frame[] | ((current: Frame[]) => Frame[])) =>
      setFrameNodes((nodes) =>
        (typeof next === "function" ? next(nodes.map(flowToFrame)) : next).map(frameToFlow),
      ),
    [],
  );
  const flowNodes = useMemo(
    () => [...frameNodes, ...nodes] as (FlowNode | FrameFlowNode)[],
    [frameNodes, nodes],
  );
  const current = useRef<Snapshot>({ nodes, edges, frames });
  current.current = { nodes, edges, frames };
  const remember = useCallback(() => pushHistory(current.current), [pushHistory]);

  // --- Workspace files ------------------------------------------------------------
  const [readyFiles, setReadyFiles] = useState<string[]>([]);
  const knownFiles = useRef(new Map<string, number>());
  /** fromRun: files that are new or changed after a run get a "ready to download" notice. */
  const refreshFiles = useCallback(async (fromRun = false) => {
    try {
      const list = await engine.listFiles();
      const before = knownFiles.current;
      const changed = list
        .filter((f) => before.get(f.name) !== f.size && !f.name.endsWith(".sample.ifc"))
        .map((f) => f.name);
      knownFiles.current = new Map(list.map((f) => [f.name, f.size]));
      if (fromRun && changed.length > 0)
        setReadyFiles((shown) => [...new Set([...shown, ...changed])]);
      setFiles(list);
      notifyHost({ type: "ifcwizard:files-changed", files: list });
    } catch {
      // engine not ready yet: the list is refreshed after the next run
    }
  }, []);

  // --- Sample: build and test on a part of a big model (see useSample.ts) -----------
  const loadPaths = modelPaths(
    nodes.map((n) => ({
      type: n.data.spec.type_id,
      values: n.data.values,
      enabled: n.data.enabled,
    })),
  );
  const sample = useSample(engine, loadPaths, engineReady, setMessage);
  const sampleRef = useRef(sample);
  sampleRef.current = sample;

  // --- Load the node library: first the mask (built with the editor), then the engine's ---
  useEffect(() => {
    let fromEngine = false;
    void engine.nodeMask?.().then((mask) => {
      const allowed = scriptsAllowed();
      if (mask?.length && !fromEngine)
        setSpecs(mask.map((s) => ({ ...s, blocked: s.runs_code && !allowed })));
    });
    engine
      .listNodes()
      .then((list) => {
        fromEngine = true;
        setSpecs(list);
        setEngineReady(true);
        notifyHost({
          type: "ifcwizard:ready",
          version: packageInfo.version,
          nodeCount: list.length,
        });
        setMessage(null);
        void refreshFiles();
      })
      .catch((err) =>
        setMessage(`${languages[detectLanguage()].backendDown} (${err.message ?? err})`),
      );
  }, [refreshFiles]);

  // --- Running ------------------------------------------------------------------
  // The "eye": which stage of the work the 3D view shows (null = the final state).
  const [viewNode, setViewNode] = useState<string | null>(null);
  const viewNodeRef = useRef(viewNode);
  viewNodeRef.current = viewNode;
  const toggleViewNode = useCallback(
    (nodeId: string) => setViewNode((current) => (current === nodeId ? null : nodeId)),
    [],
  );
  const runNow = useCallback(async () => {
    const graph = sampleRef.current.apply(
      toGraphJson(current.current.nodes, current.current.edges),
    );
    if (!graph) return; // the sample is still being made: it runs when it is there
    if (!repeating.current) crashes.current = 0; // a new try (not the repeat after a crash)
    repeating.current = false;
    const id = ++runCounter.current;
    setRunning(true);
    setCrash(null);
    try {
      const res = await engine.run(graph, viewNodeRef.current);
      crashes.current = 0;
      if (id === runCounter.current) {
        setResults(res);
        notifyHost({ type: "ifcwizard:run-finished", results: res });
        setMessage(null);
      }
    } catch (err) {
      if (id === runCounter.current) setMessage(err instanceof Error ? err.message : String(err));
    } finally {
      if (id === runCounter.current) {
        setRunning(false);
        setRunningNode(null);
      }
      void refreshFiles(true); // export nodes may have written new files
    }
  }, [refreshFiles]);
  runNowRef.current = runNow;

  // --- Missions: done when the goal shows in the results -----------------------------
  useEffect(() => {
    if (!mission || mission.solved) return;
    if (!isSolved(MISSIONS[mission.id].check, current.current.nodes, results)) return;
    setMission({ ...mission, solved: true });
    setMissionsDone((done) => {
      const next = [...new Set([...done, mission.id])];
      saveProgress(next);
      return next;
    });
  }, [results, mission]);

  // --- 3D view: the scene of the last run --------------------------------------------
  const show3d = count3d(workspace) > 0;
  useEffect(() => {
    if (!show3d || !engine.scene || Object.keys(results).length === 0) return;
    let cancelled = false;
    const cache = modelCache.current;
    setSceneBusy(true);
    setSceneProgress(null);
    engine
      .scene(
        [...cache.keys()], // models we have are not sent again
        (done, total) => !cancelled && setSceneProgress([done, total]),
        exact3d,
      )
      .then((data) => {
        if (cancelled) return;
        const models = data.models
          .map((m) => (m.unchanged ? cache.get(m.version) : (cache.set(m.version, m), m)))
          .filter((m): m is SceneModel => Boolean(m));
        const used = new Set(models.map((m) => m.version));
        for (const version of cache.keys()) if (!used.has(version)) cache.delete(version);
        setScene({
          models,
          previews: data.previews,
          stage: data.stage ?? null,
          origin: data.origin,
        });
        if (data.fallback) setMessage(t("view3dFallback"));
      })
      .catch((err) => setMessage(err instanceof Error ? err.message : String(err)))
      .finally(() => !cancelled && setSceneBusy(false));
    return () => {
      cancelled = true;
    };
  }, [results, show3d, exact3d]);

  // An uploaded IFC file: show its model as soon as its triangles are ready (IFClite,
  // about 3 s), while Python still opens it for the nodes (much longer for big files).
  const [earlyProgress, setEarlyProgress] = useState<[number, number] | null>(null);
  const sceneNow = useRef(scene);
  sceneNow.current = scene;
  const exactNow = useRef(exact3d);
  exactNow.current = exact3d;
  useEffect(() => {
    if (!engine.earlyScene) return;
    engine.onModelProgress = (_name, done, total) =>
      setEarlyProgress(done < total ? [done, total] : null);
    // Python's scene (complete: GlobalIds, highlighting) always wins over the early one
    const pythonShown = () =>
      (sceneNow.current?.models ?? []).some((m) => !m.key.startsWith("early:"));
    // each computed part shows at once: the model builds up instead of popping up at the end
    engine.onModelChunk = (name, model, origin) => {
      if (exactNow.current || pythonShown() || !usedFiles().has(name)) return;
      setScene((now) => {
        const prefix = `early:${name}#`;
        const parts = (now?.models ?? []).filter((m) => m.key.startsWith(prefix));
        const key = `${prefix}${parts.length}`;
        const part = { key, version: key, draft: true, ...model };
        return { models: [...parts, part], previews: [], origin, stage: null };
      });
    };
    engine.onModelReady = (name, ok) => {
      setEarlyProgress(null);
      if (!ok || exactNow.current || pythonShown() || !usedFiles().has(name)) return;
      void engine.earlyScene?.(name).then((early) => {
        if (early && !pythonShown()) setScene({ ...early, stage: null });
      });
    };
    return () => {
      engine.onModelProgress = undefined;
      engine.onModelChunk = undefined;
      engine.onModelReady = undefined;
    };
  }, []);

  useEffect(() => {
    setPickedInfo(null);
    if (!picked || !engine.elementInfo) return;
    let cancelled = false;
    engine
      .elementInfo(picked.model, picked.element.id)
      .then((info) => !cancelled && setPickedInfo(info))
      .catch((err) => !cancelled && setPickedInfo({ error: String(err) } as ElementInfo));
    return () => {
      cancelled = true;
    };
  }, [picked]);

  // Only things that change the result trigger a run (not moving or selecting nodes).
  const runKey = useMemo(
    () =>
      JSON.stringify([
        nodes.map((n) => [n.id, n.data.spec.type_id, n.data.values, n.data.enabled]),
        edges.map((e) => e.id),
        viewNode,
        sample.key,
      ]),
    [nodes, edges, viewNode, sample.key],
  );
  // The shown node was deleted: back to the final state.
  useEffect(() => {
    if (viewNode && !nodes.some((n) => n.id === viewNode)) setViewNode(null);
  }, [nodes, viewNode]);
  useEffect(() => {
    if (!autoRun || specs.length === 0) return;
    const timer = setTimeout(runNow, AUTO_RUN_DELAY_MS);
    return () => clearTimeout(timer);
  }, [runKey, autoRun, specs.length, runNow]);

  // --- Canvas events --------------------------------------------------------------
  const isFrame = (id: string) => id.startsWith(FRAME_PREFIX);
  const onNodesChange = useCallback(
    (changes: NodeChange<FlowNode | FrameFlowNode>[]) => {
      if (changes.some((c) => c.type === "remove")) remember();
      const forFrames = changes.filter((c) => "id" in c && isFrame(c.id));
      const forNodes = changes.filter((c) => !("id" in c) || !isFrame(c.id));
      if (forNodes.length)
        setNodes((ns) => applyNodeChanges(forNodes as NodeChange<FlowNode>[], ns));
      if (forFrames.length)
        setFrameNodes((fs) => applyNodeChanges(forFrames as NodeChange<FrameFlowNode>[], fs));
    },
    [remember],
  );
  const updateFrame = useCallback(
    (id: string, change: Partial<Frame>) => {
      remember();
      setFrameNodes((fs) =>
        fs.map((n) =>
          n.id === FRAME_PREFIX + id ? frameToFlow({ ...flowToFrame(n), ...change }) : n,
        ),
      );
    },
    [remember],
  );
  const frameContext = useMemo(() => ({ update: updateFrame }), [updateFrame]);

  // Dragging a frame moves the nodes inside it.
  const frameDrag = useRef<{
    start: { x: number; y: number };
    nodes: Map<string, { x: number; y: number }>;
  } | null>(null);
  const onNodeDragStart = (_: unknown, node: FlowNode | FrameFlowNode) => {
    remember();
    if (node.type !== "frame") return;
    const frame = (node as FrameFlowNode).data.frame;
    const inside = new Map<string, { x: number; y: number }>();
    for (const n of current.current.nodes) {
      const cx = n.position.x + (n.measured?.width ?? 180) / 2;
      const cy = n.position.y + (n.measured?.height ?? 80) / 2;
      if (cx > frame.x && cx < frame.x + frame.width && cy > frame.y && cy < frame.y + frame.height)
        inside.set(n.id, { ...n.position });
    }
    frameDrag.current = { start: { ...node.position }, nodes: inside };
  };
  const onNodeDrag = (_: unknown, node: FlowNode | FrameFlowNode) => {
    const drag = frameDrag.current;
    if (node.type !== "frame" || !drag) return;
    const dx = node.position.x - drag.start.x;
    const dy = node.position.y - drag.start.y;
    setNodes((ns) =>
      ns.map((n) => {
        const start = drag.nodes.get(n.id);
        return start ? { ...n, position: { x: start.x + dx, y: start.y + dy } } : n;
      }),
    );
  };

  /** Story view: remove one step with its wires. */
  const removeStep = (nodeId: string) => {
    remember();
    setNodes((ns) => ns.filter((n) => n.id !== nodeId));
    setEdges((es) => es.filter((e) => e.source !== nodeId && e.target !== nodeId));
  };

  /** Ctrl+A: select all nodes, frames and wires (then Delete, drag, Ctrl+G, Ctrl+C ...). */
  const selectAll = () => {
    setNodes((ns) => ns.map((n) => (n.selected ? n : { ...n, selected: true })));
    setFrameNodes((fs) => fs.map((f) => (f.selected ? f : { ...f, selected: true })));
    setEdges((es) => es.map((e) => (e.selected ? e : { ...e, selected: true })));
  };

  /** Ctrl+G: a frame around the selected nodes. */
  const frameSelection = () => {
    const picked = current.current.nodes.filter((n) => n.selected);
    if (picked.length === 0) return;
    remember();
    const left = Math.min(...picked.map((n) => n.position.x)) - 30;
    const top = Math.min(...picked.map((n) => n.position.y)) - 56;
    const right = Math.max(...picked.map((n) => n.position.x + (n.measured?.width ?? 180))) + 30;
    const bottom = Math.max(...picked.map((n) => n.position.y + (n.measured?.height ?? 80))) + 30;
    const frame: Frame = {
      id: Math.random().toString(36).slice(2, 9),
      title: t("frameDefault"),
      color: FRAME_COLORS[current.current.frames.length % FRAME_COLORS.length],
      x: left,
      y: top,
      width: right - left,
      height: bottom - top,
      selected: true,
    };
    setFrames((fs) => [...fs.map((f) => ({ ...f, selected: false })), frame]);
    setNodes((ns) => ns.map((n) => ({ ...n, selected: false })));
  };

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

  /** ⌘K / Ctrl+K: search in the middle of the window, the node goes to the centre. */
  const openSpotlight = () => {
    const rect = canvasRef.current?.getBoundingClientRect();
    const centre = rect
      ? { x: rect.left + rect.width / 2 - 90, y: rect.top + rect.height / 3 }
      : { x: 0, y: 0 };
    setSearch({ screen: null, flow: screenToFlowPosition(centre), filter: null });
  };

  // --- Editing ----------------------------------------------------------------------
  /** Place a new node on the canvas (from the toolbar, a drop or the quick search). */
  const addNodeAt = (
    spec: NodeSpec,
    position: { x: number; y: number },
    values: Record<string, unknown> = {},
  ): FlowNode => {
    remember();
    const node: FlowNode = {
      id: newId(),
      type: "ifc",
      position,
      selected: true,
      data: { spec, values, enabled: true },
    };
    setNodes((ns) => [...ns.map((n) => ({ ...n, selected: false })), node]);
    return node;
  };

  /** Quick search result picked. If it was opened from a wire, connect the new node. */
  const addNodeFromSearch = (spec: NodeSpec) => {
    if (!search) return;
    const node = addNodeAt(spec, search.flow);
    const { filter, fromNode, fromPort } = search;
    if (filter && fromNode && fromPort) {
      const port = firstCompatiblePort(spec, filter);
      if (port && filter.from === "source") connect(fromNode, fromPort, node.id, port, [node]);
      if (port && filter.from === "target") connect(node.id, port, fromNode, fromPort, [node]);
    }
    setSearch(null);
  };

  /**
   * Toolbar click: put the node in the middle of the visible canvas. Each
   * further click moves a bit down-right, so new nodes don't hide each other.
   */
  const clickCount = useRef(0);
  const addNodeInView = (spec: NodeSpec, values: Record<string, unknown> = {}) => {
    const rect = canvasRef.current?.getBoundingClientRect();
    const step = (clickCount.current++ % 8) * 30;
    if (!rect && hasStory(workspace)) {
      // story view: the tool becomes the next step (placed after the last node)
      const last = storyOrder(current.current.nodes, current.current.edges).at(-1);
      const at = last
        ? { x: last.position.x + (last.measured?.width ?? 220) + 90, y: last.position.y }
        : { x: 0, y: 0 };
      addNodeAt(spec, at, values);
      return;
    }
    if (!rect) {
      // The node editor is closed or hidden: bring it back, the node is placed there.
      changeWorkspace(withNodes(workspace));
      setMaximized((id) =>
        panes(workspace).find((p) => p.id === id)?.editor === "3d" ? null : id,
      );
      addNodeAt(spec, { x: step, y: step }, values);
      return;
    }
    const center = screenToFlowPosition({
      x: rect.left + rect.width / 2 - 90 + step,
      y: rect.top + rect.height / 3 + step,
    });
    addNodeAt(spec, center, values);
  };

  /** Drop on the canvas: a tool from the toolbar, or files from the computer. */
  const onCanvasDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const typeId = e.dataTransfer.getData(DRAG_TYPE);
    const spec = typeId ? specMap.get(typeId) : undefined;
    if (spec) {
      addNodeAt(spec, screenToFlowPosition({ x: e.clientX - 90, y: e.clientY - 15 }));
    } else if (e.dataTransfer.files.length) {
      // a dropped IFC model gets its "Load IFC" node (it shows in 3D right away)
      const loader = specMap.get("ifc.load");
      const used = usedFiles();
      let at = screenToFlowPosition({ x: e.clientX - 90, y: e.clientY - 15 });
      for (const file of Array.from(e.dataTransfer.files)) {
        if (!loader || !/\.ifc$/i.test(file.name) || used.has(file.name)) continue;
        addNodeAt(loader, at, { path: file.name });
        at = { x: at.x, y: at.y + 140 };
      }
      void uploadFiles(e.dataTransfer.files, used);
    }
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
    setFrames(state.frames ?? []);
  };

  const toggleEnabled = () => {
    remember();
    setNodes((ns) =>
      ns.map((n) => (n.selected ? { ...n, data: { ...n.data, enabled: !n.data.enabled } } : n)),
    );
  };

  /** The selected nodes (and the wires between them) as graph JSON. */
  const selectionAsGraph = (): GraphJson | null => {
    const picked = nodes.filter((n) => n.selected);
    if (picked.length === 0) return null;
    const ids = new Set(picked.map((n) => n.id));
    return toGraphJson(
      picked,
      edges.filter((e) => ids.has(e.source) && ids.has(e.target)),
    );
  };

  const reportMissing = (missing: string[]) => {
    if (missing.length) setMessage(`${t("missingNodes")} ${missing.join(", ")}`);
  };

  /** Add the nodes of a graph to the canvas, next to the originals (paste). */
  const insertGraph = (graph: GraphJson) => {
    const loaded = fromGraphJson(withNewIds(graph, newId), specMap);
    reportMissing(loaded.missing);
    if (loaded.nodes.length === 0) return;
    remember();
    // The clipboard may contain anything: code nodes need the user's approval.
    const pasted = quarantine(loaded.nodes).map((n) => ({ ...n, selected: true }));
    setNodes((ns) => [...ns.map((n) => ({ ...n, selected: false })), ...pasted]);
    setEdges((es) => [...es, ...loaded.edges]);
  };

  /**
   * Replace the whole canvas with a graph (upload, share link, host, autosave).
   * `trusted` is only true for the user's own autosave. From any other source,
   * code nodes are loaded disabled until the user approves them.
   */
  const loadGraph = (
    graph: GraphJson,
    options: { withHistory?: boolean; trusted?: boolean } = {},
  ) => {
    const loaded = fromGraphJson(graph, specMap);
    if (options.withHistory ?? true) remember();
    setNodes(options.trusted ? loaded.nodes : quarantine(loaded.nodes));
    setEdges(loaded.edges);
    setFrames((graph.frames ?? []).map((f) => ({ ...f, selected: false })));
    setMessage(null);
    reportMissing(loaded.missing);
  };

  /** Code nodes from the user's approval banner: enable them, or just show them. */
  // Scripts switched off by the site can't be approved, so they get their own notice.
  const quarantinedNodes = nodes.filter((n) => n.data.quarantined && !n.data.spec.blocked);
  const blockedNodes = nodes.filter((n) => n.data.spec.blocked);
  const approveCode = () => {
    remember();
    setNodes((ns) =>
      ns.map((n) =>
        n.data.quarantined ? { ...n, data: { ...n.data, quarantined: false, enabled: true } } : n,
      ),
    );
  };
  const showCode = () => {
    setNodes((ns) => ns.map((n) => ({ ...n, selected: Boolean(n.data.quarantined) })));
    void fitView({ nodes: quarantinedNodes.map((n) => ({ id: n.id })), duration: 300 });
  };

  /** Start screen: open an example (ours, so it is trusted) with the sample model. */
  const openExample = async (example: Example) => {
    if (example.needsSampleModel) {
      const bytes = new Uint8Array(await (await fetch(SAMPLE_MODEL.url)).arrayBuffer());
      await engine.writeFile(SAMPLE_MODEL.name, bytes);
      await refreshFiles();
    }
    loadGraph(example.graph, { trusted: true });
    window.setTimeout(() => void fitView({ duration: 300 }), 50);
  };

  /** The wizard's model choice as a workspace file name (copies the sample building in). */
  const resolveModel = async (choice: string): Promise<string> => {
    if (choice !== SAMPLE_BUILDING) return choice;
    const name = "sample_building.ifc";
    const bytes = new Uint8Array(await (await fetch(sampleBuildingUrl)).arrayBuffer());
    await engine.writeFile(name, bytes);
    await refreshFiles();
    return name;
  };

  /**
   * Put wizard nodes on the canvas. On an empty canvas they become the graph,
   * otherwise they are added below the existing nodes (new ids, own frame).
   */
  const placeWizardGraph = (graph: GraphJson, title: string) => {
    setWizardOpen(false);
    const existing = current.current;
    if (existing.nodes.length === 0) {
      loadGraph(graph, { trusted: true });
    } else {
      const bottom = Math.max(
        ...existing.nodes.map((n) => n.position.y),
        ...existing.frames.map((f) => f.y + f.height),
      );
      const top = Math.min(
        ...(graph.frames ?? []).map((f) => f.y),
        ...graph.nodes.map((n) => n.position.y),
      );
      const dy = bottom + 160 - top;
      const suffix = Math.random().toString(36).slice(2, 7);
      const id = (old: string) => `${old}-${suffix}`;
      const before = toGraphJson(existing.nodes, existing.edges, existing.frames);
      loadGraph(
        {
          ...before,
          nodes: [
            ...before.nodes,
            ...graph.nodes.map((n) => ({
              ...n,
              id: id(n.id),
              position: { x: n.position.x, y: n.position.y + dy },
            })),
          ],
          edges: [
            ...before.edges,
            ...graph.edges.map((e) => ({ ...e, source: id(e.source), target: id(e.target) })),
          ],
          frames: [
            ...(before.frames ?? []),
            ...(graph.frames ?? []).map((f) => ({ ...f, id: id(f.id), y: f.y + dy })),
          ],
        },
        { trusted: !existing.nodes.some((n) => n.data.quarantined) },
      );
    }
    setMessage(`${t("wizardCreated")}: ${title}`);
    window.setTimeout(() => void fitView({ duration: 300 }), 50);
    if (!autoRun) window.setTimeout(() => void runNow(), 100);
  };

  /** A mission of the learning landscape: its first steps on the sample building, as a story. */
  const startMission = async (id: string) => {
    await resolveModel(SAMPLE_BUILDING);
    setResults({}); // results of an earlier try must not count
    loadGraph(missionGraph(MISSIONS[id]), { trusted: true });
    changeWorkspace(preset("story"));
    setMaximized(null);
    setViewNode(null);
    setLearnOpen(false);
    setAutoRun(true); // every change shows its result right away
    setMission({ id, solved: false });
  };

  const createFromRecipe = async (recipe: Recipe, answers: Answers) => {
    const model = await resolveModel(String(answers.model ?? ""));
    placeWizardGraph(buildRecipeGraph(recipe, { ...answers, model }, lang), recipe.title[lang]);
  };

  const createFromAi = async (graph: GraphJson, choice: string, title: string) => {
    placeWizardGraph(fillModel(graph, await resolveModel(choice)), title);
  };

  const newGraph = () => {
    remember(); // "New" can be undone with Ctrl+Z
    setNodes([]);
    setEdges([]);
    setFrames([]);
    setResults({});
  };

  // --- Files -------------------------------------------------------------------------
  const save = () => {
    downloadFile(
      "graph.ifcwizard.json",
      stableJson(toGraphJson(nodes, edges, frames)),
      "application/json",
    );
  };

  const openFile = async (file: File) => {
    try {
      const graph = JSON.parse(await file.text()) as GraphJson;
      if (!looksLikeGraph(graph)) throw new Error(`${file.name}: not an IFC Wizard graph`);
      loadGraph(graph);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err));
    }
  };

  /**
   * Files dropped or chosen by the user. IFC Wizard graphs are opened, everything
   * else (IFC, Excel, CSV, PDF, ...) goes into the workspace for the nodes.
   */
  /** Files the nodes use (values such as Load IFC's path). */
  const usedFiles = () =>
    new Set(current.current.nodes.flatMap((n) => Object.values(n.data.values)));

  /** `used`: the files the nodes used before this upload (default: now). */
  const uploadFiles = async (list: FileList | File[], used = usedFiles()) => {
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
      // a new version of a file a node uses may change the result
      if (stored.some((name) => used.has(name))) void runNow();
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

  const copyShareLink = async () => {
    const link = await createShareLink(toGraphJson(nodes, edges, frames));
    try {
      await navigator.clipboard.writeText(link);
      setMessage(link.length > MAX_LINK_LENGTH ? t("linkTooLong") : t("linkCopied"));
    } catch {
      // Clipboard blocked (e.g. inside an iframe): show the link in the address bar instead.
      window.history.replaceState(null, "", link);
      setMessage(t("linkInAddressBar"));
    }
  };

  // --- Keep the work: autosave + open from link ------------------------------------------
  const restored = useRef(false);
  useEffect(() => {
    if (specs.length === 0 || restored.current) return;
    restored.current = true;
    void (async () => {
      const linked = await readGraphFromLink();
      const graph = linked ?? loadAutosave();
      if (graph && looksLikeGraph(graph)) {
        // Only the user's own autosave is trusted, a link may come from anyone.
        loadGraph(graph, { withHistory: false, trusted: !linked });
        setMessage(linked ? t("linkOpened") : t("restored"));
        // Remove the graph from the address bar: from now on autosave keeps the
        // edits, and a reload must not bring back the old version from the link.
        if (linked)
          window.history.replaceState(null, "", window.location.pathname + window.location.search);
      }
    })();
    // runs once, as soon as the node library is known
  }, [specs]);

  useEffect(() => {
    if (!restored.current) return; // don't overwrite the autosave before it was restored
    const timer = setTimeout(() => {
      const graph = toGraphJson(nodes, edges, frames);
      saveAutosave(graph);
      notifyHost({ type: "ifcwizard:graph-changed", graph });
    }, AUTOSAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [nodes, edges, frames]);

  // --- Clipboard: copy / cut / paste nodes as JSON text --------------------------------------
  // Uses the system clipboard, so nodes can be pasted into another tab, another
  // IFC Wizard instance (e.g. inside bimvibe), or sent to someone as text.
  const onClipboard = useRef<(e: ClipboardEvent) => void>(() => undefined);
  onClipboard.current = (e: ClipboardEvent) => {
    const target = e.target instanceof Element ? e.target : null;
    if (target?.closest("input, textarea, select")) return; // normal text copy/paste
    if (e.type === "copy" || e.type === "cut") {
      const graph = selectionAsGraph();
      if (!graph) return;
      e.clipboardData?.setData("text/plain", stableJson(graph));
      e.preventDefault();
      if (e.type === "cut") {
        remember();
        const ids = new Set(graph.nodes.map((n) => n.id));
        setNodes((ns) => ns.filter((n) => !ids.has(n.id)));
        setEdges((es) => es.filter((ed) => !ids.has(ed.source) && !ids.has(ed.target)));
      }
    } else if (e.type === "paste") {
      const text = e.clipboardData?.getData("text/plain") ?? "";
      // 1) Cells copied from Excel -> a new table node with that data
      const tableSpec = specMap.get("data.table");
      if (tableSpec && looksLikeTable(text)) {
        e.preventDefault();
        const rows = rowsFromMatrix(parseTsv(text));
        addNodeInView(tableSpec, { rows });
        setMessage(`${t("tablePasted")}: ${rows.length}`);
        return;
      }
      // 2) Nodes copied from IFC Wizard (JSON)
      try {
        const data = JSON.parse(text);
        if (!looksLikeGraph(data)) return;
        e.preventDefault();
        insertGraph(data);
      } catch {
        // not JSON: ignore
      }
    }
  };
  useEffect(() => {
    const handler = (e: ClipboardEvent) => onClipboard.current(e);
    for (const type of ["copy", "cut", "paste"] as const) document.addEventListener(type, handler);
    return () => {
      for (const type of ["copy", "cut", "paste"] as const)
        document.removeEventListener(type, handler);
    };
  }, []);

  // --- Embedding: a host page (e.g. bimvibe) controls IFC Wizard in an iframe -------------------
  const embedHandlers = useRef<() => EmbedHandlers>(() => ({}) as EmbedHandlers);
  embedHandlers.current = () => ({
    loadGraph: (graph) => loadGraph(graph),
    addFile: async (name, data) => {
      const used = usedFiles().has(name);
      await engine.writeFile(name, data);
      await refreshFiles();
      if (used) void runNow(); // a new name: the graph that uses it runs when it comes
    },
    run: () => void runNow(),
    getGraph: () =>
      toGraphJson(current.current.nodes, current.current.edges, current.current.frames),
    readFile: (name) => engine.readFile(name),
  });
  useEffect(() => listenToHost(() => embedHandlers.current()), []);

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
    if (mod && key === "k") {
      e.preventDefault();
      openSpotlight();
      return;
    }
    if (typing) return; // let text fields handle their own keys
    if (mod && key === "z" && !e.shiftKey) restore(undo(current.current));
    else if (mod && (key === "y" || (key === "z" && e.shiftKey))) restore(redo(current.current));
    else if (mod && key === "e") toggleEnabled();
    else if (mod && key === "g") frameSelection();
    else if (mod && key === "a" && (overCanvas.current || clickedCanvas.current)) selectAll();
    else if (mod && key === "o") fileInput.current?.click();
    else if (e.key === "F1") {
      const url = nodes.find((n) => n.selected)?.data.spec.docs_url;
      if (url && /^https?:\/\//i.test(url)) window.open(url, "_blank", "noopener");
    } else return;
    e.preventDefault();
  };
  useEffect(() => {
    const handler = (e: KeyboardEvent) => onKey.current(e);
    // a click anywhere decides whether the node editor is the active area
    const pointer = (e: PointerEvent) =>
      (clickedCanvas.current = Boolean(canvasRef.current?.contains(e.target as Node)));
    window.addEventListener("keydown", handler);
    window.addEventListener("keyup", handler);
    window.addEventListener("pointerdown", pointer, true);
    return () => {
      window.removeEventListener("keydown", handler);
      window.removeEventListener("keyup", handler);
      window.removeEventListener("pointerdown", pointer, true);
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
  const pickFile = useCallback(
    async (file: File) => {
      // Not waiting for the engine (it may still start): the 3D view shows an IFC model
      // already, Python gets the file as soon as it is ready.
      const used = usedFiles().has(file.name);
      void engine
        .writeFile(file.name, new Uint8Array(await file.arrayBuffer()))
        .then(() => refreshFiles())
        // same name, new content: recompute (a new name changes the node: auto-run does it)
        .then(() => {
          if (used) void runNow();
        })
        .catch((err) => setMessage(err instanceof Error ? err.message : String(err)));
      return file.name;
    },
    [refreshFiles, runNow],
  );
  /** Fix "input is empty": put the suggested node to the left and connect it. */
  const addSourceRef = useRef<(nodeId: string, port: string, typeId: string) => void>(
    () => undefined,
  );
  addSourceRef.current = (nodeId, port, typeId) => {
    const target = current.current.nodes.find((n) => n.id === nodeId);
    const spec = specMap.get(typeId);
    const input = target?.data.spec.inputs.find((p) => p.name === port);
    if (!target || !spec || !input) return;
    const node = addNodeAt(spec, { x: target.position.x - 280, y: target.position.y });
    const output = firstCompatiblePort(spec, { portType: input.type, from: "target" });
    if (output) connect(node.id, output, nodeId, port, [node]);
  };
  const addSource = useCallback(
    (nodeId: string, port: string, typeId: string) => addSourceRef.current(nodeId, port, typeId),
    [],
  );

  // --- Guided building: "what next?" after a node (guide.ts, recipes/guide.json) ---------
  const guideRef = useRef({
    add: (_nodeId: string, _step: NextStep) => undefined as void,
    before: (_nodeId: string, _step: NextStep) => undefined as void,
    search: (_nodeId: string) => undefined as void,
  });
  /** Show a node and the one it was added for, with room for the menus around them. */
  const followWork = (ids: string[], padding: FitViewOptions["padding"] = 0.35) =>
    window.setTimeout(
      () =>
        void fitView({ nodes: ids.map((id) => ({ id })), duration: 300, padding, maxZoom: 1.1 }),
      50,
    );
  // "What comes before?" opens left of the new node (about 240 px wide)
  const ROOM_LEFT: FitViewOptions["padding"] = {
    top: "60px",
    right: "60px",
    bottom: "60px",
    left: "290px",
  };
  guideRef.current = {
    /** The suggested node goes to the right of its source (below earlier followers). */
    add: (nodeId, step) => {
      const source = current.current.nodes.find((n) => n.id === nodeId);
      if (!source) return;
      const followers = current.current.edges.filter((e) => e.source === nodeId).length;
      const position = {
        x: source.position.x + (source.measured?.width ?? 220) + 90,
        y: source.position.y + followers * 170,
      };
      // e.g. a table after "Set Property" lists the property just written
      const values = step.values
        ? presetValues(step.values, source.data.spec, source.data.values)
        : {};
      const node = addNodeAt(step.spec, position, values);
      connect(nodeId, step.from, node.id, step.to, [node]);
      // The model it also needs comes from upstream (e.g. Load IFC two steps back).
      const graph = current.current.nodes.map((n) => ({ id: n.id, spec: n.data.spec }));
      for (const port of step.spec.inputs) {
        if (port.name === step.to || port.type !== "ifc_file") continue;
        const found = upstreamSource(nodeId, port.type, graph, current.current.edges);
        if (found) connect(found.node, found.port, node.id, port.name, [node]);
      }
      followWork([nodeId, node.id]); // the previous and the new step in view
    },
    /** The suggested node goes to the left of the node whose input it fills. */
    before: (nodeId, step) => {
      const target = current.current.nodes.find((n) => n.id === nodeId);
      if (!target) return;
      const incoming = current.current.edges.filter((e) => e.target === nodeId);
      const position = {
        x: target.position.x - 320,
        y: target.position.y + incoming.length * 170,
      };
      const node = addNodeAt(step.spec, position);
      // inserted into a wire: what came in there now goes through the new node
      const wire = step.via && incoming.find((e) => e.targetHandle === step.to);
      if (wire && wire.sourceHandle && step.via)
        connect(wire.source, wire.sourceHandle, node.id, step.via, [node]);
      connect(node.id, step.from, nodeId, step.to, [node]); // replaces that wire
      // its model is the one the target works on (not the target's own output: a loop)
      const model = incoming.find((e) =>
        target.data.spec.inputs.some((p) => p.name === e.targetHandle && p.type === "ifc_file"),
      );
      for (const port of step.spec.inputs) {
        if (model?.sourceHandle && port.type === "ifc_file" && port.name !== step.via)
          connect(model.source, model.sourceHandle, node.id, port.name, [node]);
      }
      followWork([node.id, nodeId], ROOM_LEFT);
    },
    /** The search, filtered to what fits the node's first output. */
    search: (nodeId) => {
      const source = current.current.nodes.find((n) => n.id === nodeId);
      const output = source?.data.spec.outputs[0];
      if (!source || !output) return;
      const flow = {
        x: source.position.x + (source.measured?.width ?? 220) + 90,
        y: source.position.y,
      };
      setSearch({
        screen: null, // in the middle, like ⌘K
        flow,
        filter: { portType: output.type, from: "source" },
        fromNode: nodeId,
        fromPort: output.name,
      });
    },
  };
  const addNext = useCallback(
    (nodeId: string, step: NextStep) => guideRef.current.add(nodeId, step),
    [],
  );
  const addBefore = useCallback(
    (nodeId: string, step: NextStep) => guideRef.current.before(nodeId, step),
    [],
  );
  const searchNext = useCallback((nodeId: string) => guideRef.current.search(nodeId), []);
  // a running mission highlights the block it asks for
  const missionGoal = mission && !mission.solved ? MISSIONS[mission.id].check.type : undefined;
  const nextFor = useCallback(
    (nodeId: string) => {
      const node = current.current.nodes.find((n) => n.id === nodeId);
      return node ? nextSteps(node.data.spec, specMap, mode, related, missionGoal) : [];
    },
    [specMap, mode, related, missionGoal],
  );
  const beforeFor = useCallback(
    (nodeId: string, optional: boolean) => {
      const { nodes: all, edges: wires } = current.current;
      const spec = all.find((n) => n.id === nodeId)?.data.spec;
      if (!spec) return [];
      // per wired input: what may follow its source there (to insert in between)
      const wired = new Map<string, NextStep[]>();
      for (const wire of wires.filter((e) => e.target === nodeId)) {
        const source = all.find((n) => n.id === wire.source)?.data.spec;
        if (!source || !wire.targetHandle || wired.has(wire.targetHandle)) continue;
        const after = nextSteps(source, specMap, mode, related);
        wired.set(
          wire.targetHandle,
          after.filter((s) => s.from === wire.sourceHandle),
        );
      }
      return beforeSteps(spec, specMap, mode, related, wired, lang, optional);
    },
    [specMap, mode, related, connectedInputs, lang], // connectedInputs: new wires, new steps
  );
  const focusNode = useCallback(
    (nodeId: string) => {
      setNodes((ns) => ns.map((n) => ({ ...n, selected: n.id === nodeId })));
      void fitView({ nodes: [{ id: nodeId }], duration: 300, maxZoom: 1.2 });
    },
    [fitView],
  );
  /**
   * "Use as selection": a node "Elements by GlobalId" with the picked elements,
   * connected to the node that provides their model (the last one in the chain).
   */
  const useSelection = () => {
    const spec = specMap.get("ifc.by_global_id");
    if (!spec || picks.length === 0) return;
    const byModel = new Map<string, string[]>();
    for (const p of picks) {
      if (!p.element.global_id) continue;
      byModel.set(p.model, [...(byModel.get(p.model) ?? []), p.element.global_id]);
    }
    // how far down the graph each node is (longer chain = later state of the model)
    const depth = new Map<string, number>();
    const depthOf = (id: string, seen = new Set<string>()): number => {
      if (depth.has(id)) return depth.get(id)!;
      if (seen.has(id)) return 0;
      seen.add(id);
      const value = Math.max(
        0,
        ...edges.filter((e) => e.target === id).map((e) => depthOf(e.source, seen) + 1),
      );
      depth.set(id, value);
      return value;
    };
    const created: FlowNode[] = [];
    for (const [model, ids] of byModel) {
      let source: { node: FlowNode; port: string } | null = null;
      for (const node of nodes) {
        for (const [port, value] of Object.entries(results[node.id]?.outputs ?? {})) {
          const v = value as { kind?: string; model?: string } | null;
          if (v?.kind !== "ifc_file" || v.model !== model) continue;
          if (!source || depthOf(node.id) > depthOf(source.node.id)) source = { node, port };
        }
      }
      const position = source
        ? { x: source.node.position.x + 300, y: source.node.position.y + 160 + created.length * 40 }
        : { x: 0, y: 0 };
      const node = addNodeAt(spec, position, { global_ids: ids.join(", ") });
      created.push(node);
      if (source) connect(source.node.id, source.port, node.id, "file", [node]);
    }
    if (!hasNodesPane()) changeWorkspace(withNodes(workspace));
    window.setTimeout(
      () =>
        void fitView({ nodes: created.map((n) => ({ id: n.id })), duration: 300, maxZoom: 1.1 }),
      80,
    );
  };
  const hasNodesPane = () => panes(workspace).some((p) => p.editor === "nodes");
  const workspaceRef = useRef(workspace);
  workspaceRef.current = workspace;
  const focusGlobalIds = useCallback(
    (ids: string[]) => {
      if (ids.length === 0) return;
      // no 3D view open: open one next to the nodes
      if (count3d(workspaceRef.current) === 0) changeWorkspace(preset("split"));
      setFocus({ ids, token: Date.now() });
    },
    [changeWorkspace],
  );
  const typeLabel = useCallback(
    (typeId: string) => {
      const spec = specMap.get(typeId);
      return spec ? nodeLabel(spec, lang) : typeId;
    },
    [specMap, lang],
  );
  const nodeName = useCallback(
    (nodeId: string) => {
      const node = current.current.nodes.find((n) => n.id === nodeId);
      return node ? nodeLabel(node.data.spec, lang) : nodeId;
    },
    [lang],
  );
  const downloadNamed = useCallback(async (name: string) => {
    try {
      downloadFile(name, await engine.readFile(name));
      setReadyFiles((shown) => shown.filter((n) => n !== name));
    } catch (err) {
      setMessage(err instanceof Error ? err.message : String(err));
    }
  }, []);
  // The notice disappears by itself after a while.
  useEffect(() => {
    if (readyFiles.length === 0) return;
    const timer = window.setTimeout(() => setReadyFiles([]), 12000);
    return () => window.clearTimeout(timer);
  }, [readyFiles]);
  // only this flag goes into the context: dragging nodes must not re-render every node
  const singleSelection = nodes.filter((n) => n.selected).length === 1;
  const context = useMemo(
    () => ({
      setValue,
      connectedInputs,
      results,
      files: fileNames,
      pickFile,
      downloadFile: (name: string) => void downloadNamed(name),
      viewNode,
      toggleViewNode,
      addSource,
      focusNode,
      focusGlobalIds,
      typeLabel,
      nodeName,
      lang,
      mode,
      nextSteps: nextFor,
      addNext,
      beforeSteps: beforeFor,
      addBefore,
      searchNext,
      singleSelection,
    }),
    [
      nextFor,
      addNext,
      beforeFor,
      addBefore,
      searchNext,
      singleSelection,
      addSource,
      focusNode,
      focusGlobalIds,
      typeLabel,
      nodeName,
      setValue,
      connectedInputs,
      results,
      fileNames,
      pickFile,
      downloadNamed,
      viewNode,
      toggleViewNode,
      lang,
      mode,
    ],
  );

  const statusText = !engineReady
    ? (message ?? t("engineStarting")) // start progress, runs wait for it
    : running
      ? runningNode
        ? t("runningNode").replace("{node}", nodeName(runningNode))
        : t("running")
      : sample.busy
        ? t("sampleBusy")
        : crash !== null
          ? t("pythonCrashed").replace("{node}", crash ? nodeName(crash) : "…")
          : (message ??
            (sample.size !== null
              ? t("sampleShown").replace("{n}", sample.elements.toLocaleString(lang))
              : `${specs.length} ${t("nodesLoaded")}`));

  // --- Names shown in the library, the search and the info panel ----------------------------
  const branchName = (branch: LibraryBranch) => {
    const { kind, key } = branch.name;
    if (kind === "group") return t(key);
    if (kind === "category") return categoryName(key, lang);
    return kind === "domain" ? domainName(key, lang) : moduleName(key, lang);
  };
  const categoryOf = (spec: NodeSpec) => {
    const group = t(groupOf(spec).label);
    // Groups with one section don't repeat it ("Find", not "Find › Find & read").
    if (!isAdvanced(spec))
      return groupOf(spec).categories.length === 1
        ? group
        : `${group} › ${categoryName(spec.category, lang)}`;
    return `${group} › ${moduleName(advancedPath(spec).module, lang)}`;
  };
  // Colours from the colour nodes (Color, Color by Property, clash check): later nodes win.
  const coloring = useMemo(() => {
    const map: ColorMap = new Map();
    const legends: { title: string; node: string; entries: ColoringJson["legend"] }[] = [];
    for (const node of nodes) {
      if (!node.data.enabled) continue;
      for (const value of Object.values(results[node.id]?.outputs ?? {})) {
        const item = value as ColoringJson | null;
        if (!item || typeof item !== "object" || item.kind !== "coloring") continue;
        for (const [model, ids] of Object.entries(item.elements)) {
          if (!map.has(model)) map.set(model, new Map());
          for (const [id, hex] of Object.entries(ids)) map.get(model)!.set(Number(id), hex);
        }
        if (item.legend.length)
          legends.push({
            title: item.title,
            node: nodeLabel(node.data.spec, lang),
            entries: item.legend,
          });
      }
    }
    return { map, legends };
  }, [nodes, results, lang]);
  const selectedNodes = nodes.filter((n) => n.selected);
  const selectedKey = selectedNodes.map((n) => n.id).join(",");
  /**
   * The elements a selected node is about -> blue in the 3D view:
   *   1. elements it puts out (not "rest" / "removed" of a filter),
   *   2. otherwise the elements that come IN (Set Property, Color by Property, ...),
   *   3. and GlobalIds in table rows (Elements to Table, a pasted Excel list, ...).
   * The 3D view uses the first of these that is visible in the model (see Viewer3D).
   */
  const highlight = useMemo(() => {
    const ids = selectedKey ? selectedKey.split(",") : [];
    const outputs = new Map<string, Set<number>>();
    const inputs = new Map<string, Set<number>>();
    const globalIds = new Set<string>();
    const visit = (value: unknown, into: Map<string, Set<number>>, depth = 0) => {
      if (depth > 8 || !value || typeof value !== "object") return;
      if (Array.isArray(value)) return value.forEach((v) => visit(v, into, depth + 1));
      const record = value as Record<string, unknown>;
      if (record.kind === "element" && typeof record.model === "string") {
        if (!into.has(record.model)) into.set(record.model, new Set());
        into.get(record.model)!.add(Number(record.id));
        return;
      }
      if (record.kind) return; // a model, a colouring, a vector, ...
      for (const [key, v] of Object.entries(record)) {
        if (typeof v === "string" && /globalid$/i.test(key.replace(/\s/g, ""))) globalIds.add(v);
        else visit(v, into, depth + 1);
      }
    };
    const NOT_AFFECTED = /^(rest|removed|missing|unmatched_rows)$/;
    for (const id of ids) {
      for (const [port, value] of Object.entries(results[id]?.outputs ?? {}))
        if (!NOT_AFFECTED.test(port)) visit(value, outputs);
      for (const edge of edges)
        if (edge.target === id && edge.sourceHandle)
          visit(results[edge.source]?.outputs[edge.sourceHandle], inputs);
    }
    const names = ids
      .map((id) => nodes.find((n) => n.id === id))
      .filter((n): n is FlowNode => Boolean(n))
      .map((n) => nodeLabel(n.data.spec, lang));
    return {
      elements: outputs,
      fallback: inputs,
      globalIds: [...globalIds],
      nodes: new Set(ids),
      label: names.length > 2 ? `${names.length} Nodes` : names.join(", "),
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedKey, results, edges, lang]);
  // Vectors of the selected nodes -> arrows in 3D
  const vectors = useMemo(
    () =>
      vectorPreview(
        (selectedKey ? selectedKey.split(",") : []).flatMap((id) => {
          const node = nodes.find((n) => n.id === id);
          return node ? [{ spec: node.data.spec, result: results[id] }] : [];
        }),
        scene?.origin,
      ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [selectedKey, results, scene?.origin],
  );
  // Selecting a node shows the node again in the info panel, not the picked element.
  useEffect(() => {
    if (selectedKey) setPicked(null);
  }, [selectedKey]);
  const inspected = selectedNodes.length === 1 ? selectedNodes[0] : null;

  const currentPreset = matchPreset(workspace);
  // The node editor (rendered inside whichever pane shows "Nodes").
  const nodesCanvas = (
    <main
      ref={canvasRef}
      className="canvas"
      onDoubleClick={onDoubleClick}
      onPointerEnter={() => (overCanvas.current = true)}
      onPointerLeave={() => (overCanvas.current = false)}
      onDragOver={(e) => {
        e.preventDefault();
        e.dataTransfer.dropEffect = "copy";
      }}
      onDrop={onCanvasDrop}
    >
      <ReactFlow<FlowNode | FrameFlowNode>
        nodes={flowNodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        onConnectEnd={onConnectEnd}
        isValidConnection={isValidConnection}
        onNodeDragStart={onNodeDragStart}
        onNodeDrag={onNodeDrag}
        onNodeDragStop={() => (frameDrag.current = null)}
        onPaneContextMenu={(e) => e.preventDefault()}
        zoomOnDoubleClick={false}
        panOnDrag={[1, 2]}
        selectionOnDrag
        // Shift (like Rhino, Revit) or Ctrl/Cmd + click: add a node to the selection or take it out
        multiSelectionKeyCode={["Shift", "Meta", "Control"]}
        deleteKeyCode={["Backspace", "Delete"]}
        minZoom={0.1}
        fitView
        proOptions={{ hideAttribution: false }}
      >
        <Background variant={BackgroundVariant.Dots} gap={20} size={1.2} />
        <Controls showInteractive={false} />
        {nodes.length > 0 && (
          <MiniMap
            pannable
            zoomable
            position="top-right"
            style={{ width: 168, height: 112 }}
            nodeBorderRadius={6}
          />
        )}
      </ReactFlow>

      <div className="toasts">
        {readyFiles.length > 0 && (
          <div className="toast" role="status">
            <FileCheck size={16} />
            <span>
              <strong>{t("filesReady")}</strong> {t("filesReadyText")}
            </span>
            {readyFiles.slice(0, 3).map((name) => (
              <button
                key={name}
                className="button primary"
                onClick={() => void downloadNamed(name)}
              >
                <Download size={14} /> {name}
              </button>
            ))}
            <button
              className="icon-button"
              aria-label={t("close")}
              title={t("close")}
              onClick={() => setReadyFiles([])}
            >
              <X size={15} />
            </button>
          </div>
        )}
        {blockedNodes.length > 0 && (
          <div className="toast" role="status">
            <Lock size={16} />
            <span>
              <strong>{t("scriptsOffTitle").replace("{n}", String(blockedNodes.length))}</strong>{" "}
              {t("scriptsOffText")}
            </span>
          </div>
        )}
        {quarantinedNodes.length > 0 && (
          <div className="toast warning" role="alert">
            <ShieldAlert size={16} />
            <span>
              <strong>
                {t("codeWarningTitle").replace("{n}", String(quarantinedNodes.length))}
              </strong>{" "}
              {t("codeWarningText")}
            </span>
            <button className="button" onClick={showCode}>
              {t("codeShow")}
            </button>
            <button className="button primary" onClick={approveCode}>
              {t("codeEnable")}
            </button>
          </div>
        )}
      </div>

      {nodes.length === 0 && specs.length > 0 && (
        <StartScreen
          t={t}
          onOpenExample={(example) => void openExample(example)}
          onOpenGraph={() => fileInput.current?.click()}
          onSearch={openSpotlight}
          onWizard={() => setWizardOpen(true)}
          onLearn={() => setLearnOpen(true)}
        />
      )}
    </main>
  );

  // --- Render ------------------------------------------------------------------------------
  return (
    <EditorContext.Provider value={context}>
      {/* overlays: shown whatever the panes are (also without the node editor) */}
      {learnOpen && (
        <Landscape
          lang={lang}
          typeLabel={typeLabel}
          done={missionsDone}
          hasWork={nodes.length > 0}
          onPlay={(id) => void startMission(id)}
          onClose={() => setLearnOpen(false)}
        />
      )}
      {wizardOpen && (
        <Wizard
          lang={lang}
          files={files}
          specs={specs}
          onCreateGraph={(graph, model, title) => void createFromAi(graph, model, title)}
          onUpload={(list) => uploadFiles(list)}
          onCreate={(recipe, answers) => void createFromRecipe(recipe, answers)}
          onClose={() => setWizardOpen(false)}
        />
      )}
      {nodes.length > 0 && (
        <div className="hint-bar">
          {t("hintBar")}
          <a href={SOURCE_URL} target="_blank" rel="noopener">
            {/* AGPL §13: users of a network service must be able to get the source. */}
            Source (AGPL-3.0)
          </a>
        </div>
      )}
      {search && (
        <NodeSearch
          specs={specs}
          screenPosition={search.screen}
          filter={search.filter}
          placeholder={t("searchPlaceholder")}
          noResults={t("noResults")}
          labelOf={(spec) => nodeLabel(spec, lang)}
          categoryOf={categoryOf}
          mode={mode}
          onPick={addNodeFromSearch}
          onClose={() => setSearch(null)}
        />
      )}
      <FrameContext.Provider value={frameContext}>
        <div className="app">
          <header className="titlebar">
            <div className="titlebar-side">
              <button
                className={`icon-button ${showLibrary ? "active" : ""}`}
                title={t("toggleLibrary")}
                aria-label={t("toggleLibrary")}
                onClick={() => toggleSidebar("library", !showLibrary)}
              >
                <PanelLeft size={18} />
              </button>
              <span className="brand">
                <span className="brand-mark" aria-hidden />
                IFC Wizard
              </span>
              <div className="divider" />
              <button
                className="icon-button"
                title={`${t("undo")} (Ctrl+Z)`}
                aria-label={t("undo")}
                onClick={() => restore(undo(current.current))}
              >
                <Undo2 size={17} />
              </button>
              <button
                className="icon-button"
                title={`${t("redo")} (Ctrl+Shift+Z)`}
                aria-label={t("redo")}
                onClick={() => restore(redo(current.current))}
              >
                <Redo2 size={17} />
              </button>
              <div className="divider" />
              <div className="segmented icons" role="radiogroup" aria-label={t("layout")}>
                {(
                  [
                    ["story", <BookOpenText size={15} key="i" />, t("layoutStory")],
                    ["nodes", <Workflow size={15} key="i" />, t("layoutNodes")],
                    ["split", <Columns2 size={15} key="i" />, t("layoutSplit")],
                    ["four", <LayoutGrid size={15} key="i" />, t("layoutFour")],
                    ["3d", <Box size={15} key="i" />, t("layout3d")],
                  ] as [Preset, JSX.Element, string][]
                ).map(([name, icon, label]) => (
                  <button
                    key={name}
                    role="radio"
                    aria-checked={currentPreset === name}
                    aria-label={label}
                    title={label}
                    className={currentPreset === name ? "active" : ""}
                    onClick={() => {
                      changeWorkspace(preset(name));
                      setMaximized(null);
                    }}
                  >
                    {icon}
                  </button>
                ))}
              </div>
              {sample.available && (loadPaths.length > 0 || sample.size !== null) && (
                <div className="run-group sample-group">
                  <select
                    className="pane-select sample-select"
                    value={sample.size ?? ""}
                    title={t("sampleHint")}
                    aria-label={t("sampleHint")}
                    onChange={(e) => sample.choose(e.target.value ? Number(e.target.value) : null)}
                  >
                    <option value="">{t("wholeModel")}</option>
                    {SAMPLE_SIZES.map((n) => (
                      <option key={n} value={n}>
                        {t("sampleOf").replace("{n}", n.toLocaleString(lang))}
                      </option>
                    ))}
                  </select>
                  {sample.size !== null && (
                    <>
                      <button
                        className="icon-button"
                        title={t("sampleRedraw")}
                        aria-label={t("sampleRedraw")}
                        disabled={sample.busy}
                        onClick={sample.redraw}
                      >
                        <Dices size={16} />
                      </button>
                      <button
                        className="button"
                        title={t("runWholeHint")}
                        aria-label={t("runWholeHint")}
                        onClick={() => {
                          sample.choose(null);
                          if (!autoRun) window.setTimeout(() => void runNow(), 100);
                        }}
                      >
                        <Play size={13} /> {t("runWhole")}
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>

            <div className="segmented" role="radiogroup" aria-label="Mode">
              {(["simple", "pro"] as const).map((m) => (
                <button
                  key={m}
                  role="radio"
                  aria-checked={mode === m}
                  className={mode === m ? "active" : ""}
                  title={t(m === "simple" ? "modeSimpleHint" : "modeProHint")}
                  onClick={() => changeMode(m)}
                >
                  {t(m === "simple" ? "modeSimple" : "modePro")}
                </button>
              ))}
            </div>

            <div className="titlebar-side right">
              <span
                className={`status-text ${crash !== null && engineReady ? "warning" : ""}`}
                role="status"
                title={statusText}
              >
                {(running || !engineReady) && <LoaderCircle className="spin" size={14} />}
                {statusText}
              </span>
              <button
                className="button wizard-button"
                title={t("wizardHint")}
                onClick={() => setWizardOpen(true)}
              >
                <Wand2 size={15} /> {t("wizard")}
              </button>
              <button
                className="icon-button"
                title={`${t("searchTools")} (⌘K)`}
                aria-label={t("searchTools")}
                onClick={openSpotlight}
              >
                <Search size={17} />
              </button>
              <button
                className="icon-button"
                title={t("shareLink")}
                aria-label={t("shareLink")}
                onClick={() => void copyShareLink()}
              >
                <Link2 size={17} />
              </button>
              <button
                className="icon-button"
                title={t("appearance")}
                aria-label={t("appearance")}
                onClick={() => changeTheme(currentTheme() === "dark" ? "light" : "dark")}
              >
                {currentTheme() === "dark" ? <Sun size={17} /> : <Moon size={17} />}
              </button>
              <MoreMenu
                label={t("more")}
                items={[
                  { label: t("newGraph"), icon: <FilePlus size={15} />, onClick: newGraph },
                  {
                    label: t("open"),
                    icon: <Upload size={15} />,
                    shortcut: "⌘O",
                    onClick: () => fileInput.current?.click(),
                  },
                  { label: t("save"), icon: <Download size={15} />, shortcut: "⌘S", onClick: save },
                  {
                    label: "Source code (AGPL-3.0)",
                    icon: <Code2 size={15} />,
                    onClick: () => window.open(SOURCE_URL, "_blank", "noopener"),
                  },
                ]}
                footer={
                  <>
                    <div className="segmented small" role="radiogroup" aria-label={t("appearance")}>
                      {(
                        [
                          ["light", <Sun size={13} key="i" />, t("themeLight")],
                          ["dark", <Moon size={13} key="i" />, t("themeDark")],
                          ["system", <Monitor size={13} key="i" />, t("themeSystem")],
                        ] as const
                      ).map(([choice, icon, label]) => (
                        <button
                          key={choice}
                          role="radio"
                          aria-checked={theme === choice}
                          className={theme === choice ? "active" : ""}
                          onClick={() => changeTheme(choice)}
                        >
                          {icon} {label}
                        </button>
                      ))}
                    </div>
                    <div className="segmented small" role="radiogroup" aria-label={t("view3d")}>
                      {([false, true] as const).map((exact) => (
                        <button
                          key={String(exact)}
                          role="radio"
                          aria-checked={exact3d === exact}
                          className={exact3d === exact ? "active" : ""}
                          title={t(exact ? "view3dExactHint" : "view3dFastHint")}
                          onClick={() => {
                            setExact3d(exact);
                            localStorage.setItem("ifcwizard.view3d", exact ? "exact" : "fast");
                          }}
                        >
                          <Box size={13} /> {t(exact ? "view3dExact" : "view3dFast")}
                        </button>
                      ))}
                    </div>
                    <div className="segmented small" role="radiogroup" aria-label={t("language")}>
                      {(["de", "en", "fr"] as const).map((l) => (
                        <button
                          key={l}
                          role="radio"
                          aria-checked={lang === l}
                          className={lang === l ? "active" : ""}
                          onClick={() => {
                            setLang(l);
                            localStorage.setItem("ifcwizard.lang", l);
                          }}
                        >
                          {l.toUpperCase()}
                        </button>
                      ))}
                    </div>
                  </>
                }
              />
              <div className="run-group">
                <button
                  className="button primary"
                  onClick={runNow}
                  disabled={specs.length === 0}
                  title={t("run")}
                >
                  <Play size={14} fill="currentColor" /> {t("run")}
                </button>
                <label className="switch" title={t("autoRun")}>
                  <input
                    type="checkbox"
                    checked={autoRun}
                    onChange={(e) => setAutoRun(e.target.checked)}
                  />
                  <span className="switch-track" aria-hidden />
                  <span>{t("autoRun")}</span>
                </label>
              </div>
              <button
                className={`icon-button ${showInspector ? "active" : ""}`}
                title={t("toggleInspector")}
                aria-label={t("toggleInspector")}
                onClick={() => toggleSidebar("inspector", !showInspector)}
              >
                <PanelRight size={18} />
              </button>
            </div>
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
          </header>

          <div className="workspace-row">
            {showLibrary && (
              <Library
                specs={specs}
                mode={mode}
                labelOf={(spec) => nodeLabel(spec, lang)}
                descriptionOf={(spec) => nodeDescription(spec, lang)}
                branchName={branchName}
                texts={{
                  search: t("searchTools"),
                  noResults: t("noResults"),
                  reads: t("reads"),
                  changes: t("changes"),
                  loading: t("loadingTools"),
                }}
                onAdd={addNodeInView}
              />
            )}

            <Workspace
              layout={workspace}
              maximized={maximized}
              onChange={changeWorkspace}
              onMaximize={setMaximized}
              renderPane={(pane) =>
                pane.editor === "nodes" ? (
                  nodesCanvas
                ) : pane.editor === "story" ? (
                  <StoryView
                    nodes={nodes}
                    edges={edges}
                    onSelect={(id) =>
                      setNodes((ns) => ns.map((n) => ({ ...n, selected: n.id === id })))
                    }
                    onRemove={removeStep}
                    onStart={(typeId) => {
                      const spec = specMap.get(typeId);
                      if (spec) addNodeAt(spec, { x: 0, y: 0 });
                    }}
                    onLearn={() => setLearnOpen(true)}
                    onWizard={() => setWizardOpen(true)}
                    banner={
                      mission && (
                        <MissionBanner
                          key={mission.id}
                          mission={MISSIONS[mission.id]}
                          solved={mission.solved}
                          lang={lang}
                          typeLabel={typeLabel}
                          hasNext={MISSION_ORDER.indexOf(mission.id) < MISSION_ORDER.length - 1}
                          onNext={() =>
                            void startMission(MISSION_ORDER[MISSION_ORDER.indexOf(mission.id) + 1])
                          }
                          onMap={() => setLearnOpen(true)}
                          onClose={() => setMission(null)}
                        />
                      )
                    }
                  />
                ) : (
                  <Suspense fallback={<div className="viewer viewer-loading" />}>
                    <Viewer3D
                      camera={pane.camera}
                      scene={scene}
                      fitKey={sample.key}
                      highlighted={highlight.elements}
                      highlightedNodes={highlight.nodes}
                      highlightFallback={highlight.fallback}
                      highlightGlobalIds={highlight.globalIds}
                      highlightLabel={highlight.label}
                      picked={picks}
                      onPick={setPicked}
                      stage={
                        scene?.stage
                          ? (() => {
                              const node = nodes.find((n) => n.id === scene.stage);
                              return node ? nodeLabel(node.data.spec, lang) : scene.stage;
                            })()
                          : null
                      }
                      onShowFinal={() => setViewNode(null)}
                      busy={sceneBusy || earlyProgress !== null}
                      coloring={coloring.map}
                      vectors={vectors}
                      focus={focus}
                      legends={coloring.legends}
                      texts={{
                        fit: t("fit"),
                        xray: t("xray"),
                        edges: t("edges"),
                        shapes: t("shapes"),
                        empty: engine.scene ? t("viewerEmpty") : t("viewerServer"),
                        lost: t("viewerLost"),
                        hint: t("viewerHint"),
                        hintFlat: t("viewerHintFlat"),
                        stage: t("stageShown"),
                        final: t("stageFinal"),
                        finalHint: t("stageFinalHint"),
                        backToFinal: t("stageBack"),
                        busy: (() => {
                          const count = sceneProgress ?? earlyProgress;
                          return count
                            ? `${t("sceneBusy")} ${count[0].toLocaleString(lang)} / ${count[1].toLocaleString(lang)}`
                            : t("sceneBusy");
                        })(),
                        colors: t("showColors"),
                        section: t("section"),
                        highlighted: t("highlighted"),
                        measure: t("measure"),
                        measureFirst: t("measureFirst"),
                        measureSecond: t("measureSecond"),
                        distance: t("distance"),
                        sectionPlan: t("sectionPlan"),
                      }}
                    />
                  </Suspense>
                )
              }
              texts={{
                editors: { nodes: t("editorNodes"), "3d": t("editor3d"), story: t("editorStory") },
                cameras: {
                  persp: t("cameraPersp"),
                  top: t("viewTop"),
                  front: t("viewFront"),
                  side: t("viewSide"),
                },
                splitRight: t("splitRight"),
                splitDown: t("splitDown"),
                maximize: t("maximize"),
                restore: t("restore"),
                close: t("closeView"),
              }}
            />

            {showInspector && (
              <Inspector
                page={inspectorPage}
                onPage={setInspectorPage}
                node={inspected}
                picked={picked ? { ...picked, info: pickedInfo } : null}
                pickCount={picks.length}
                onUseSelection={useSelection}
                onFrameSelection={frameSelection}
                onClosePicked={() => setPicked(null)}
                selectedCount={selectedNodes.length}
                result={inspected ? results[inspected.id] : undefined}
                texts={{
                  info: t("info"),
                  files: t("files"),
                  tipsTitle: t("tipsTitle"),
                  tips: [t("tip1"), t("tip2"), t("tip3"), t("tip4"), t("tip5"), t("tip6")],
                  help: t("help"),
                  results: t("results"),
                  selected: t("selected"),
                  element: t("element"),
                  storey: t("storey"),
                  typeName: t("typeName"),
                  materials: t("materials"),
                  properties: t("properties"),
                  close: t("close"),
                  picked: t("pickedCount"),
                  useSelection: t("useSelection"),
                  addHint: t("pickAddHint"),
                  frameSelection: t("frameSelection"),
                  status: {
                    ok: t("stOk"),
                    error: t("stError"),
                    skipped: t("stSkipped"),
                    disabled: t("stDisabled"),
                    idle: t("stIdle"),
                  },
                }}
                labelOf={(node) => nodeLabel(node.data.spec, lang)}
                descriptionOf={(node) => nodeDescription(node.data.spec, lang)}
                portLabel={(name) => portLabel(name, lang)}
                breadcrumb={(node) => categoryOf(node.data.spec)}
                fileCount={files.length}
                stageButton={
                  inspected &&
                  inspected.data.spec.outputs.some((p) =>
                    ["ifc_file", "element", "geometry"].includes(p.type),
                  ) ? (
                    <button
                      className={`button stage-button ${viewNode === inspected.id ? "primary" : ""}`}
                      onClick={() => {
                        toggleViewNode(inspected.id);
                        if (count3d(workspace) === 0) changeWorkspace(preset("split"));
                      }}
                    >
                      <Eye size={14} />
                      {viewNode === inspected.id ? t("stageBack") : t("stageHere")}
                    </button>
                  ) : null
                }
                filesPanel={
                  <FilesPanel
                    files={files}
                    labels={{
                      upload: t("upload"),
                      download: t("download"),
                      remove: t("remove"),
                      dropHint: t("dropHint"),
                    }}
                    onUpload={(list) => void uploadFiles(list)}
                    onDownload={(name) => void downloadWorkspaceFile(name)}
                    onDelete={(name) => void deleteWorkspaceFile(name)}
                  />
                }
              />
            )}
          </div>
          {/* Suggestions for every file-path input of the nodes */}
          <datalist id="ifcwizard-files">
            {fileNames.map((name) => (
              <option key={name} value={name} />
            ))}
          </datalist>
        </div>
      </FrameContext.Provider>
    </EditorContext.Provider>
  );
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
