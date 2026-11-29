// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// The 3D view next to the node editor (like the viewport in Blender or the
// Rhino view next to Grasshopper):
//
//   ┌──────────────────────────────────────┐
//   │ [⤢] [Top|Front|Side|3D] [X-ray] [Edges] [Shapes] │  floating tool bar
//   │                                      │
//   │          the model, shapes           │  left drag: turn · right drag: move
//   │                                      │  wheel: zoom · click: pick element
//   └──────────────────────────────────────┘  double-click: zoom to element
//
// The elements of the selected node are shown in blue, the rest of the model
// becomes see-through. The picked element is orange; its details appear in
// the info panel. three.js is only loaded when this view is opened.
import { Box, Grid2x2, Maximize, ScanEye, Shapes, View } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { onThemeChange, currentTheme } from "../theme";
import type { SceneData } from "../types";
import { SceneView, type Picked, type ViewName } from "../viewer/SceneView";

interface Props {
  scene: SceneData | null;
  /** Element ids of the selected nodes, by model key. */
  highlighted: Map<string, Set<number>>;
  highlightedNodes: Set<string>;
  picked: Picked | null;
  onPick: (picked: Picked | null) => void;
  /** Tell the parent which model versions the view has (for the next request). */
  viewRef: (view: SceneView | null) => void;
  texts: {
    fit: string;
    views: Record<ViewName, string>;
    xray: string;
    edges: string;
    shapes: string;
    empty: string;
    lost: string;
    hint: string;
  };
}

export default function Viewer3D(props: Props) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<SceneView | null>(null);
  const [lost, setLost] = useState(false);
  const [xray, setXray] = useState(false);
  const [edges, setEdges] = useState(true);
  const [shapes, setShapes] = useState(true);
  const { scene, highlighted, highlightedNodes, picked, onPick, viewRef } = props;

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
    viewRef(created);
    const stop = onThemeChange((theme) => created.setTheme(theme === "dark"));
    return () => {
      stop();
      viewRef(null);
      created.dispose();
      view.current = null;
    };
  }, [viewRef]);

  useEffect(() => {
    if (scene) view.current?.setScene(scene);
  }, [scene]);
  useEffect(
    () => view.current?.setHighlight(highlighted, highlightedNodes),
    [highlighted, highlightedNodes],
  );
  useEffect(() => view.current?.setPicked(picked), [picked]);
  useEffect(() => view.current?.setXray(xray), [xray]);
  useEffect(() => view.current?.setEdges(edges), [edges]);
  useEffect(() => view.current?.setShapes(shapes), [shapes]);

  // A click (not a drag) picks the element under the mouse.
  const down = useRef<{ x: number; y: number } | null>(null);
  const onPointerDown = (e: React.PointerEvent) => {
    down.current = e.button === 0 ? { x: e.clientX, y: e.clientY } : null;
  };
  const onPointerUp = (e: React.PointerEvent) => {
    const start = down.current;
    down.current = null;
    if (!start || Math.hypot(e.clientX - start.x, e.clientY - start.y) > 4) return;
    onPick(view.current?.pick(e.clientX, e.clientY) ?? null);
  };
  const onDoubleClick = (e: React.MouseEvent) => {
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
      <div className="viewer-toolbar">
        <button className="icon-button" title={texts.fit} onClick={() => view.current?.fit()}>
          <Maximize size={16} />
        </button>
        <div className="segmented small">
          {(["top", "front", "side", "iso"] as const).map((name) => (
            <button key={name} onClick={() => view.current?.view(name)}>
              {texts.views[name]}
            </button>
          ))}
        </div>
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
          className={`icon-button ${shapes ? "active" : ""}`}
          title={texts.shapes}
          aria-pressed={shapes}
          onClick={() => setShapes(!shapes)}
        >
          <Shapes size={16} />
        </button>
      </div>
      {lost && (
        <div className="viewer-message">
          <View size={22} />
          {texts.lost}
        </div>
      )}
      {!lost && empty && (
        <div className="viewer-message">
          <Box size={22} />
          {texts.empty}
        </div>
      )}
      {!lost && !empty && <div className="viewer-hint">{texts.hint}</div>}
    </div>
  );
}
