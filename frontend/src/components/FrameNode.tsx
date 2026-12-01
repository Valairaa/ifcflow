// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// A frame around a group of nodes, with a title and a colour (like the groups
// in Grasshopper). It comes first, so it is drawn below the nodes; only its
// title bar and resize handles take the mouse, clicks on its area go through
// to wires and canvas. Moving it moves the nodes inside.
//
//   ┌ Outer walls ───────────────────────────┐   double-click the title: rename
//   │  [node] ── [node] ── [node]            │   when selected: colour dots and
//   └────────────────────────────────────────┘   handles to resize
//
// Frames are saved with the graph ("frames" in the JSON); the engine ignores them.
import { NodeResizer, type Node, type NodeProps } from "@xyflow/react";
import { createContext, memo, useContext, useState } from "react";

export interface Frame {
  id: string;
  title: string;
  color: string;
  x: number;
  y: number;
  width: number;
  height: number;
  /** UI only, not saved */
  selected?: boolean;
}

export type FrameFlowNode = Node<{ frame: Frame }, "frame">;

export const FRAME_COLORS = ["#007aff", "#34c759", "#ff9500", "#ff2d55", "#af52de", "#8e8e93"];
/** React Flow ids of frames start with this, so they never mix with node ids. */
export const FRAME_PREFIX = "frame:";

export const FrameContext = createContext<{
  update: (id: string, change: Partial<Frame>) => void;
}>({ update: () => undefined });

/** Frame (graph data) -> React Flow node. */
export function frameToFlow(frame: Frame): FrameFlowNode {
  return {
    id: FRAME_PREFIX + frame.id,
    type: "frame",
    position: { x: frame.x, y: frame.y },
    width: frame.width,
    height: frame.height,
    style: { width: frame.width, height: frame.height },
    selected: frame.selected,
    data: { frame },
  };
}

/** React Flow node -> frame (graph data), with the size React Flow measured. */
export function flowToFrame(node: FrameFlowNode): Frame {
  return {
    ...node.data.frame,
    x: node.position.x,
    y: node.position.y,
    width: node.width ?? node.measured?.width ?? node.data.frame.width,
    height: node.height ?? node.measured?.height ?? node.data.frame.height,
    selected: node.selected,
  };
}

function FrameView({ data, selected }: NodeProps<FrameFlowNode>) {
  const { frame } = data;
  const { update } = useContext(FrameContext);
  const [editing, setEditing] = useState(false);
  return (
    <div className="frame" style={{ "--frame-color": frame.color } as React.CSSProperties}>
      <NodeResizer
        isVisible={selected}
        minWidth={180}
        minHeight={100}
        color={frame.color}
        onResizeEnd={(_, box) =>
          update(frame.id, { x: box.x, y: box.y, width: box.width, height: box.height })
        }
      />
      <div className="frame-title" onDoubleClick={() => setEditing(true)}>
        {editing ? (
          <input
            className="nodrag"
            autoFocus
            defaultValue={frame.title}
            onBlur={(e) => {
              update(frame.id, { title: e.target.value.trim() || frame.title });
              setEditing(false);
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter") (e.target as HTMLInputElement).blur();
              if (e.key === "Escape") setEditing(false);
              e.stopPropagation();
            }}
          />
        ) : (
          <span>{frame.title}</span>
        )}
        {selected && !editing && (
          <span className="frame-colors nodrag">
            {FRAME_COLORS.map((color) => (
              <button
                key={color}
                aria-label={color}
                className={color === frame.color ? "on" : ""}
                style={{ background: color }}
                onClick={() => update(frame.id, { color })}
              />
            ))}
          </span>
        )}
      </div>
    </div>
  );
}

export default memo(FrameView);
