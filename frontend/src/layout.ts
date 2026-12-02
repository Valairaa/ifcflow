// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// How the main area is divided into views (like the areas in Blender or the
// viewports in Rhino). The layout is a tree:
//
//   split (row)                       ┌────────┬──────┬──────┐
//   ├── pane: nodes                   │        │ Top  │ 3D   │
//   └── split (column)                │ Nodes  ├──────┼──────┤
//       ├── split (row): top | 3D     │        │Front │ Side │
//       └── split (row): front | side └────────┴──────┴──────┘
//
// Every pane can be split (right / down), closed, maximised, or switched
// between the node editor and a 3D view. There is at most ONE node editor.
// The layout is remembered in this browser.

/** "story": the same graph as steps that read as sentences (components/StoryView.tsx). */
export type Editor = "nodes" | "3d" | "story";
/** 3D camera: perspective (turn freely) or a parallel view like a plan. */
export type Camera = "persp" | "top" | "front" | "side";

export interface Pane {
  kind: "pane";
  id: string;
  editor: Editor;
  camera: Camera;
}

export interface Split {
  kind: "split";
  /** row = side by side, column = one above the other */
  direction: "row" | "column";
  /** Share of the first child, 0..1 */
  ratio: number;
  first: LayoutNode;
  second: LayoutNode;
}

export type LayoutNode = Pane | Split;

/** At most this many 3D views (each one is a WebGL context). */
export const MAX_3D_VIEWS = 4;
const KEY = "ifcwizard.workspace";
const CAMERAS: Camera[] = ["persp", "top", "front", "side"];

let counter = 0;
const newId = () => `p${Date.now().toString(36)}${(counter++).toString(36)}`;
export const pane = (editor: Editor, camera: Camera = "persp"): Pane => ({
  kind: "pane",
  id: newId(),
  editor,
  camera,
});
const split = (
  direction: Split["direction"],
  first: LayoutNode,
  second: LayoutNode,
  ratio = 0.5,
): Split => ({ kind: "split", direction, ratio, first, second });

// --- Presets (buttons in the title bar) -----------------------------------------------------

export type Preset = "story" | "nodes" | "split" | "four" | "3d";

export function preset(name: Preset): LayoutNode {
  switch (name) {
    case "story":
      return split("row", pane("story"), pane("3d"), 0.5);
    case "nodes":
      return pane("nodes");
    case "split":
      return split("row", pane("nodes"), pane("3d"), 0.55);
    case "four":
      return split(
        "row",
        pane("nodes"),
        split(
          "column",
          split("row", pane("3d", "top"), pane("3d", "persp")),
          split("row", pane("3d", "front"), pane("3d", "side")),
        ),
        0.4,
      );
    case "3d":
      return pane("3d");
  }
}

/** Which preset the layout looks like (for the title bar), or null when customised. */
export function matchPreset(node: LayoutNode): Preset | null {
  const shape = (n: LayoutNode): string =>
    n.kind === "pane"
      ? n.editor === "nodes"
        ? "N"
        : n.editor === "story"
          ? "S"
          : n.camera
      : `${n.direction}(${shape(n.first)},${shape(n.second)})`;
  const wanted = shape(node);
  return (
    (["story", "nodes", "split", "four", "3d"] as Preset[]).find(
      (p) => shape(preset(p)) === wanted,
    ) ?? null
  );
}

// --- Reading the tree -------------------------------------------------------------------------

export function panes(node: LayoutNode): Pane[] {
  return node.kind === "pane" ? [node] : [...panes(node.first), ...panes(node.second)];
}

export const count3d = (node: LayoutNode) => panes(node).filter((p) => p.editor === "3d").length;
export const hasNodes = (node: LayoutNode) => panes(node).some((p) => p.editor === "nodes");
export const hasStory = (node: LayoutNode) => panes(node).some((p) => p.editor === "story");

/** Replace the node at `path` ("" = root, then "0"/"1" per level). */
function mapAt(node: LayoutNode, path: string, fn: (n: LayoutNode) => LayoutNode): LayoutNode {
  if (path === "") return fn(node);
  if (node.kind !== "split") return node;
  const [head, rest] = [path[0], path.slice(1)];
  return head === "0"
    ? { ...node, first: mapAt(node.first, rest, fn) }
    : { ...node, second: mapAt(node.second, rest, fn) };
}

function pathOf(node: LayoutNode, id: string, path = ""): string | null {
  if (node.kind === "pane") return node.id === id ? path : null;
  return pathOf(node.first, id, `${path}0`) ?? pathOf(node.second, id, `${path}1`);
}

// --- Changing the tree ---------------------------------------------------------------------------

/** Split a pane in two; the new half is a 3D view with a camera not yet used. */
export function splitPane(root: LayoutNode, id: string, direction: Split["direction"]): LayoutNode {
  const path = pathOf(root, id);
  if (path === null || count3d(root) >= MAX_3D_VIEWS) return root;
  const used = new Set(
    panes(root)
      .filter((p) => p.editor === "3d")
      .map((p) => p.camera),
  );
  const camera = CAMERAS.find((c) => !used.has(c)) ?? "persp";
  return mapAt(root, path, (n) => split(direction, n, pane("3d", camera)));
}

/** Remove a pane; its neighbour takes the space. The last pane can't be closed. */
export function closePane(root: LayoutNode, id: string): LayoutNode {
  const path = pathOf(root, id);
  if (!path) return root; // not found, or the root itself
  const parent = path.slice(0, -1);
  const keep = path.endsWith("0") ? "second" : "first";
  return mapAt(root, parent, (n) => (n.kind === "split" ? n[keep] : n));
}

/**
 * Change what a pane shows. Making a pane the node editor turns the other
 * node editor (there is only one) into a 3D view: the two swap.
 */
export function setPane(
  root: LayoutNode,
  id: string,
  change: Partial<Pick<Pane, "editor" | "camera">>,
): LayoutNode {
  const update = (n: LayoutNode): LayoutNode => {
    if (n.kind === "split") return { ...n, first: update(n.first), second: update(n.second) };
    if (n.id === id) return { ...n, ...change };
    if (change.editor === "nodes" && n.editor === "nodes") return { ...n, editor: "3d" };
    return n;
  };
  return update(root);
}

export function setRatio(root: LayoutNode, path: string, ratio: number): LayoutNode {
  return mapAt(root, path, (n) => (n.kind === "split" ? { ...n, ratio } : n));
}

/** The node editor is needed (e.g. a tool was added): bring it back on the left. */
export function withNodes(root: LayoutNode): LayoutNode {
  return hasNodes(root) ? root : split("row", pane("nodes"), root, 0.5);
}

// --- Remember in this browser ----------------------------------------------------------------

function valid(node: unknown, depth = 0): node is LayoutNode {
  if (!node || typeof node !== "object" || depth > 8) return false;
  const n = node as Record<string, unknown>;
  if (n.kind === "pane")
    return (
      typeof n.id === "string" &&
      (n.editor === "nodes" || n.editor === "3d" || n.editor === "story") &&
      CAMERAS.includes(n.camera as Camera)
    );
  return (
    n.kind === "split" &&
    (n.direction === "row" || n.direction === "column") &&
    typeof n.ratio === "number" &&
    valid(n.first, depth + 1) &&
    valid(n.second, depth + 1)
  );
}

export function loadLayout(): LayoutNode {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (valid(saved) && panes(saved).filter((p) => p.editor === "nodes").length <= 1) return saved;
  } catch {
    // broken entry: start with the default
  }
  return preset("story"); // new here: step by step (the node view is one click away)
}

export function saveLayout(node: LayoutNode): void {
  localStorage.setItem(KEY, JSON.stringify(node));
}
