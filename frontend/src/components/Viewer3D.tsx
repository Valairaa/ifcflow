// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The 3D view next to the node editor (like the viewport in Blender or the
// Rhino view next to Grasshopper):
//
//   ┌──────────────────────────────────────┐
//   │                    [⤢] [X-ray] [Edges] [Shapes] │  floating tool bar
//   │                                      │
//   │          the model, shapes           │  left drag: turn · right drag: move
//   │                                      │  wheel: zoom · click: pick element
//   └──────────────────────────────────────┘  double-click: zoom to element
//
// The elements of the selected node are shown in blue, the rest of the model
// becomes see-through. The picked element is orange; its details appear in
// the info panel. three.js is only loaded when this view is opened.
import {
  Box,
  Eye,
  Grid2x2,
  LoaderCircle,
  Maximize,
  Palette,
  Ruler,
  Scissors,
  ScanEye,
  Shapes,
  View,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { onThemeChange, currentTheme } from "../theme";
import type { Camera } from "../layout";
import type { SceneData } from "../types";
import { Vector3 } from "three";
import { SceneView, type ColorMap, type Picked } from "../viewer/SceneView";
import type { VectorPreview } from "../viewer/vectors";

interface Props {
  /** perspective, or a parallel view from the top / front / side */
  camera: Camera;
  scene: SceneData | null;
  /** When it changes, the next scene is fitted into view (another part of the model). */
  fitKey?: unknown;
  /** Element ids of the selected nodes, by model key. */
  highlighted: Map<string, Set<number>>;
  highlightedNodes: Set<string>;
  /** Used when the outputs have no visible elements: the elements going in, then GlobalIds. */
  highlightFallback: Map<string, Set<number>>;
  highlightGlobalIds: string[];
  /** Name(s) of the selected node(s), shown with the count. */
  highlightLabel: string;
  /** Elements picked in 3D (orange). */
  picked: Picked[];
  /** add: Shift / Cmd / Ctrl was held -> add to (or remove from) the picked elements */
  onPick: (picked: Picked | null, add?: boolean) => void;
  /** Name of the node whose stage is shown, or null = the final state. */
  stage: string | null;
  onShowFinal: () => void;
  /** The 3D shapes of a run are being computed (big models take a while). */
  busy: boolean;
  /** Colours from the colour nodes, and their legends. */
  coloring: ColorMap;
  /** Vectors of the selected nodes, drawn as arrows and dots. */
  vectors: VectorPreview;
  /** GlobalIds to show in orange and zoom to (token: a new request). */
  focus: { ids: string[]; token: number } | null;
  legends: {
    title: string;
    node: string;
    entries: { label: string; color: string; count: number }[];
  }[];
  texts: {
    fit: string;
    xray: string;
    edges: string;
    shapes: string;
    empty: string;
    lost: string;
    hint: string;
    hintFlat: string;
    stage: string;
    final: string;
    finalHint: string;
    backToFinal: string;
    busy: string;
    colors: string;
    section: string;
    highlighted: string;
    measure: string;
    measureFirst: string;
    measureSecond: string;
    distance: string;
    sectionPlan: string;
  };
}

export default function Viewer3D(props: Props) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<SceneView | null>(null);
  const [lost, setLost] = useState(false);
  const [xray, setXray] = useState(false);
  const [edges, setEdges] = useState(true);
  const [shapes, setShapes] = useState(true);
  const [colorsOn, setColorsOn] = useState(true);
  // Measuring: clicks set points instead of picking elements
  const [measuring, setMeasuring] = useState(false);
  const [points, setPoints] = useState<{ x: number; y: number; z: number }[]>([]);
  // Section plane: axis (null = off) and where it cuts (0..1 through the model)
  const [section, setSection] = useState<{ axis: "x" | "y" | "z" | null; share: number }>({
    axis: null,
    share: 0.5,
  });
  const { coloring, legends } = props;
  const { camera, scene, highlighted, highlightedNodes, picked, onPick } = props;

  useEffect(() => {
    if (!host.current) return;
    let created: SceneView;
    try {
      created = new SceneView(host.current, () => setLost(true));
    } catch {
      setLost(true); // no WebGL (old device, or switched off)
      return;
    }
    view.current = created;
    created.setTheme(currentTheme() === "dark");
    const stop = onThemeChange((theme) => created.setTheme(theme === "dark"));
    return () => {
      stop();
      created.dispose();
      view.current = null;
    };
  }, []);

  useEffect(() => view.current?.setCamera(camera), [camera]);
  const { fitKey } = props;
  useEffect(() => view.current?.fitNextScene(), [fitKey]);

  useEffect(() => {
    if (scene) view.current?.setScene(scene);
  }, [scene]);
  const { highlightFallback, highlightGlobalIds } = props;
  const [shownCount, setShownCount] = useState(0);
  useEffect(() => {
    const current = view.current;
    if (!current) return;
    // the first candidate with elements the model shows: outputs, inputs, GlobalIds
    const candidates = [highlighted, highlightFallback, current.findGlobalIds(highlightGlobalIds)];
    const chosen = candidates.find((c) => current.countVisible(c) > 0) ?? new Map();
    current.setHighlight(chosen, highlightedNodes);
    setShownCount(current.countVisible(chosen));
  }, [highlighted, highlightedNodes, highlightFallback, highlightGlobalIds, scene]);
  useEffect(() => view.current?.setPicked(picked), [picked]);
  const { focus } = props;
  const zoomedFor = useRef(0);
  useEffect(() => {
    const current = view.current;
    if (!current) return;
    // zoom once per click on a row, not again after every run
    const zoom = Boolean(focus && focus.token !== zoomedFor.current);
    if (focus) zoomedFor.current = focus.token;
    current.setFocus(focus ? current.findGlobalIds(focus.ids) : new Map(), zoom);
  }, [focus, scene]);
  useEffect(() => view.current?.setXray(xray), [xray]);
  useEffect(() => view.current?.setEdges(edges), [edges]);
  useEffect(() => view.current?.setShapes(shapes), [shapes]);
  const { vectors } = props;
  useEffect(() => view.current?.setVectors(vectors.arrows, vectors.points), [vectors, scene]);
  useEffect(() => {
    view.current?.setMeasure(points.map((p) => new Vector3(p.x, p.y, p.z)));
  }, [points]);
  useEffect(() => {
    if (!measuring) return;
    const stop = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setMeasuring(false);
      setPoints([]);
    };
    window.addEventListener("keydown", stop);
    return () => window.removeEventListener("keydown", stop);
  }, [measuring]);
  useEffect(() => view.current?.setSection(section.axis, section.share), [section, scene]);
  useEffect(() => view.current?.setColoring(colorsOn ? coloring : new Map()), [coloring, colorsOn]);

  // A click (not a drag) picks the element under the mouse.
  const down = useRef<{ x: number; y: number } | null>(null);
  const onPointerDown = (e: React.PointerEvent) => {
    down.current = e.button === 0 ? { x: e.clientX, y: e.clientY } : null;
  };
  const onPointerUp = (e: React.PointerEvent) => {
    const start = down.current;
    down.current = null;
    if (!start || Math.hypot(e.clientX - start.x, e.clientY - start.y) > 4) return;
    if (measuring) {
      const point = view.current?.measurePoint(e.clientX, e.clientY);
      if (point) setPoints((current) => (current.length >= 2 ? [point] : [...current, point]));
      return;
    }
    onPick(view.current?.pick(e.clientX, e.clientY) ?? null, e.shiftKey || e.metaKey || e.ctrlKey);
  };
  const onDoubleClick = (e: React.MouseEvent) => {
    if (measuring) return;
    const hit = view.current?.pick(e.clientX, e.clientY);
    if (hit) {
      onPick(hit);
      window.setTimeout(() => view.current?.fit(true), 0);
    }
  };

  const empty = !scene || (scene.models.length === 0 && scene.previews.length === 0);
  const { texts } = props;
  return (
    <div className="viewer">
      <div
        ref={host}
        className="viewer-canvas"
        onPointerDown={onPointerDown}
        onPointerUp={onPointerUp}
        onDoubleClick={onDoubleClick}
        onContextMenu={(e) => e.preventDefault()}
      />
      {!lost && !empty && (
        <div
          className={`stage-badge ${props.stage ? "on" : ""}`}
          title={props.stage ? "" : texts.finalHint}
        >
          <Eye size={13} />
          {props.stage ? (
            <>
              <span title={`${texts.stage}: ${props.stage}`}>
                {texts.stage}: <strong>{props.stage}</strong>
              </span>
              <button
                className="icon-button"
                title={texts.backToFinal}
                aria-label={texts.backToFinal}
                onClick={props.onShowFinal}
              >
                <X size={13} />
              </button>
            </>
          ) : (
            <span>{texts.final}</span>
          )}
        </div>
      )}
      <div className="viewer-toolbar">
        <button className="icon-button" title={texts.fit} onClick={() => view.current?.fit()}>
          <Maximize size={16} />
        </button>
        <button
          className={`icon-button ${xray ? "active" : ""}`}
          title={texts.xray}
          aria-pressed={xray}
          onClick={() => setXray(!xray)}
        >
          <ScanEye size={16} />
        </button>
        <button
          className={`icon-button ${edges ? "active" : ""}`}
          title={texts.edges}
          aria-pressed={edges}
          onClick={() => setEdges(!edges)}
        >
          <Grid2x2 size={16} />
        </button>
        <button
          className={`icon-button ${measuring ? "active" : ""}`}
          title={texts.measure}
          aria-pressed={measuring}
          onClick={() => {
            setMeasuring(!measuring);
            setPoints([]);
          }}
        >
          <Ruler size={16} />
        </button>
        <button
          className={`icon-button ${section.axis ? "active" : ""}`}
          title={texts.section}
          aria-pressed={Boolean(section.axis)}
          onClick={() => setSection({ ...section, axis: section.axis ? null : "z" })}
        >
          <Scissors size={16} />
        </button>
        <button
          className={`icon-button ${shapes ? "active" : ""}`}
          title={texts.shapes}
          aria-pressed={shapes}
          onClick={() => setShapes(!shapes)}
        >
          <Shapes size={16} />
        </button>
        {legends.length > 0 && (
          <button
            className={`icon-button ${colorsOn ? "active" : ""}`}
            title={texts.colors}
            aria-pressed={colorsOn}
            onClick={() => setColorsOn(!colorsOn)}
          >
            <Palette size={16} />
          </button>
        )}
      </div>
      {lost && (
        <div className="viewer-message">
          <View size={22} />
          {texts.lost}
        </div>
      )}
      {colorsOn && legends.length > 0 && !empty && (
        <div className="legend">
          {legends.map((legend, i) => (
            <section key={i}>
              <h5>{legend.title || legend.node}</h5>
              {legend.entries.slice(0, 12).map((entry) => (
                <div className="legend-row" key={entry.label}>
                  <span className="swatch" style={{ background: entry.color }} />
                  <span className="legend-label">{entry.label}</span>
                  <span className="count">{entry.count}</span>
                </div>
              ))}
            </section>
          ))}
        </div>
      )}
      {shownCount > 0 && !measuring && (
        <div className="highlight-badge" role="status">
          <strong>{shownCount}</strong> {texts.highlighted}
          {props.highlightLabel && <span className="muted"> · {props.highlightLabel}</span>}
        </div>
      )}
      {measuring && (
        <div className="measure-panel" role="status">
          {points.length === 2 ? (
            <>
              <strong>
                {texts.distance}{" "}
                {Math.hypot(
                  points[1].x - points[0].x,
                  points[1].y - points[0].y,
                  points[1].z - points[0].z,
                ).toFixed(3)}{" "}
                m
              </strong>
              <span className="muted">
                Δx {Math.abs(points[1].x - points[0].x).toFixed(3)} · Δy{" "}
                {Math.abs(points[1].y - points[0].y).toFixed(3)} · Δz{" "}
                {Math.abs(points[1].z - points[0].z).toFixed(3)}
              </span>
            </>
          ) : (
            <span>{points.length === 0 ? texts.measureFirst : texts.measureSecond}</span>
          )}
        </div>
      )}
      {section.axis && !empty && (
        <div className="section-panel">
          <div className="segmented small">
            {(["z", "x", "y"] as const).map((axis) => (
              <button
                key={axis}
                className={section.axis === axis ? "active" : ""}
                onClick={() => setSection({ ...section, axis })}
              >
                {axis === "z" ? texts.sectionPlan : axis.toUpperCase()}
              </button>
            ))}
          </div>
          <input
            type="range"
            min={0}
            max={1}
            step={0.005}
            value={section.share}
            aria-label={texts.section}
            onChange={(e) => setSection({ ...section, share: Number(e.target.value) })}
          />
        </div>
      )}
      {props.busy && (
        <div className="viewer-busy" role="status">
          <LoaderCircle className="spin" size={14} /> {texts.busy}
        </div>
      )}
      {!lost && empty && !props.busy && (
        <div className="viewer-message">
          <Box size={22} />
          {texts.empty}
        </div>
      )}
      {!lost && !empty && (
        <div className="viewer-hint">{camera === "persp" ? texts.hint : texts.hintFlat}</div>
      )}
    </div>
  );
}
