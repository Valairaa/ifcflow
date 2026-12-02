// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Draws the layout tree (layout.ts): panes with a small header, and lines
// between them that can be dragged.
//
//   ┌ [3D ▾] [Top ▾] ─────────────── ◫ ⊟ ⤢ ✕ ┐   header: what the pane shows,
//   │                                          │   split right / down,
//   │                                          │   maximise (or double-click
//   │                                          │   the header), close
//   └──────────────────────────────────────────┘
import { Columns2, Maximize2, Minimize2, Rows2, X } from "lucide-react";
import { useRef, type ReactNode } from "react";
import {
  MAX_3D_VIEWS,
  closePane,
  count3d,
  panes,
  setPane,
  setRatio,
  splitPane,
  type Camera,
  type Editor,
  type LayoutNode,
  type Pane,
} from "../layout";

interface Props {
  layout: LayoutNode;
  maximized: string | null;
  onChange: (layout: LayoutNode) => void;
  onMaximize: (id: string | null) => void;
  renderPane: (pane: Pane) => ReactNode;
  texts: {
    editors: Record<Editor, string>;
    cameras: Record<Camera, string>;
    splitRight: string;
    splitDown: string;
    maximize: string;
    restore: string;
    close: string;
  };
}

export default function Workspace(props: Props) {
  const { layout, maximized } = props;
  const only = maximized ? panes(layout).find((p) => p.id === maximized) : undefined;
  return (
    <div className="workspace">
      {only ? <PaneView {...props} pane={only} /> : <Node {...props} node={layout} path="" />}
    </div>
  );
}

function Node(props: Props & { node: LayoutNode; path: string }) {
  const { node, path } = props;
  const box = useRef<HTMLDivElement>(null);
  if (node.kind === "pane") return <PaneView {...props} pane={node} />;

  const startDrag = (e: React.PointerEvent) => {
    const rect = box.current?.getBoundingClientRect();
    if (!rect) return;
    e.preventDefault();
    const row = node.direction === "row";
    let latest = props.layout;
    const move = (ev: PointerEvent) => {
      const share = row
        ? (ev.clientX - rect.left) / rect.width
        : (ev.clientY - rect.top) / rect.height;
      latest = setRatio(props.layout, path, Math.min(0.9, Math.max(0.1, share)));
      props.onChange(latest);
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };

  return (
    <div ref={box} className={`split split-${node.direction}`}>
      <div className="split-part" style={{ flexBasis: `${node.ratio * 100}%` }}>
        <Node {...props} node={node.first} path={`${path}0`} />
      </div>
      <div
        className="splitter"
        role="separator"
        aria-orientation={node.direction === "row" ? "vertical" : "horizontal"}
        onPointerDown={startDrag}
        onDoubleClick={() => props.onChange(setRatio(props.layout, path, 0.5))}
      />
      <div className="split-part grow">
        <Node {...props} node={node.second} path={`${path}1`} />
      </div>
    </div>
  );
}

function PaneView(props: Props & { pane: Pane }) {
  const { pane, layout, texts, maximized } = props;
  const isMax = maximized === pane.id;
  const canSplit = count3d(layout) < MAX_3D_VIEWS && !isMax;
  const canClose = panes(layout).length > 1 && !isMax;
  const change = (next: LayoutNode) => props.onChange(next);
  return (
    <section className={`pane pane-${pane.editor}`}>
      <header
        className="pane-header"
        onDoubleClick={() => props.onMaximize(isMax ? null : pane.id)}
      >
        <select
          className="pane-select"
          value={pane.editor}
          aria-label="Editor"
          onChange={(e) => change(setPane(layout, pane.id, { editor: e.target.value as Editor }))}
          onDoubleClick={(e) => e.stopPropagation()}
        >
          {(["story", "nodes", "3d"] as const).map((editor) => (
            <option key={editor} value={editor}>
              {texts.editors[editor]}
            </option>
          ))}
        </select>
        {pane.editor === "3d" && (
          <select
            className="pane-select"
            value={pane.camera}
            aria-label="View"
            onChange={(e) => change(setPane(layout, pane.id, { camera: e.target.value as Camera }))}
            onDoubleClick={(e) => e.stopPropagation()}
          >
            {(["persp", "top", "front", "side"] as const).map((camera) => (
              <option key={camera} value={camera}>
                {texts.cameras[camera]}
              </option>
            ))}
          </select>
        )}
        <span className="pane-spacer" />
        <button
          className="icon-button split-button"
          title={texts.splitRight}
          aria-label={texts.splitRight}
          disabled={!canSplit}
          onClick={() => change(splitPane(layout, pane.id, "row"))}
        >
          <Columns2 size={14} />
        </button>
        <button
          className="icon-button split-button"
          title={texts.splitDown}
          aria-label={texts.splitDown}
          disabled={!canSplit}
          onClick={() => change(splitPane(layout, pane.id, "column"))}
        >
          <Rows2 size={14} />
        </button>
        <button
          className="icon-button"
          title={isMax ? texts.restore : texts.maximize}
          aria-label={isMax ? texts.restore : texts.maximize}
          onClick={() => props.onMaximize(isMax ? null : pane.id)}
        >
          {isMax ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
        </button>
        <button
          className="icon-button"
          title={texts.close}
          aria-label={texts.close}
          disabled={!canClose}
          onClick={() => change(closePane(layout, pane.id))}
        >
          <X size={14} />
        </button>
      </header>
      <div className="pane-body">{props.renderPane(pane)}</div>
    </section>
  );
}
