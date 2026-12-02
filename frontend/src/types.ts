// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// TypeScript versions of the JSON the Python backend sends and receives.
// Keep in sync with: src/ifcwizard/core/node.py (spec), core/graph.py (graph
// file format) and serialize.py (results).

/** One input or output of a node type (from Port.spec() in Python). */
export interface PortSpec {
  name: string;
  type: string; // "any" | "ifc_file" | "element" | "string" | "number" | "boolean" | "dict" | "geometry" | "vector"
  color: string;
  description: string;
  default: unknown;
  optional: boolean;
  access: "item" | "list";
  options: string[] | null; // -> dropdown
  widget: string | null; // "slider" | "toggle" | "code" | "file" | "output_file" | null
  accept: string | null; // file types for widget "file", e.g. ".ifc"
}

/** A node type (from Node.spec() in Python). */
export interface NodeSpec {
  type_id: string;
  label: string;
  category: string;
  description: string;
  docs_url: string | null;
  runs_code: boolean; // executes user code -> disabled when loaded from elsewhere
  blocked?: boolean; // switched off by the site (scripts=off): the engine refuses it
  inputs: PortSpec[];
  outputs: PortSpec[];
}

/** The saved graph file (same as Graph.to_dict() in Python). */
export interface GraphJson {
  format_version: number;
  nodes: {
    id: string;
    type: string;
    values: Record<string, unknown>;
    position: { x: number; y: number };
    enabled: boolean;
  }[];
  edges: { source: string; source_port: string; target: string; target_port: string }[];
  /** Frames around groups of nodes (editor only, the engine ignores them). */
  frames?: {
    id: string;
    title: string;
    color: string;
    x: number;
    y: number;
    width: number;
    height: number;
  }[];
}

/** Result of one node after a run (from serialize.result_to_json). */
export interface NodeResultJson {
  status: "ok" | "error" | "skipped" | "disabled";
  error: string | null;
  /** Why it could not run, so the editor can explain and offer a fix (see engine.py). */
  hint?:
    | {
        kind: "missing_input";
        port: string;
        type: string;
        suggest: string | null;
        widget?: string | null;
      }
    | { kind: "upstream"; node: string }
    | null;
  duration_ms: number;
  cached: boolean;
  outputs: Record<string, unknown>;
}

/** Data stored inside each React Flow node. */
export interface FlowNodeData extends Record<string, unknown> {
  spec: NodeSpec;
  values: Record<string, unknown>; // what the user typed into unconnected inputs
  enabled: boolean;
  /** Set when a code node came from someone else and the user hasn't approved it yet. */
  quarantined?: boolean;
}

// --- 3D view (from src/ifcwizard/scene.py and web.scene) ----------------------------------

export interface SceneElement {
  id: number;
  global_id: string | null;
  ifc_class: string;
  name: string | null;
}

/** One model as triangle buffers (metres, world coordinates minus SceneData.origin). */
export interface SceneModel {
  key: string;
  version: string;
  /** True when the view already has this version: no buffers are sent. */
  unchanged?: boolean;
  schema?: string;
  positions?: Uint8Array; // float32 x, y, z
  normals?: Uint8Array; // float32
  colors?: Uint8Array; // float32 r, g, b
  indices?: Uint8Array; // uint32, opaque triangles first
  transparent_from?: number; // first transparent triangle
  triangle_element?: Uint8Array; // uint32 index into elements, per triangle
  elements?: SceneElement[];
  /** A part of a model that is still building up (no edge lines, the camera follows it). */
  draft?: boolean;
}

/** A shape from a geometry output of a node. */
export interface ScenePreview {
  node: string;
  positions: Uint8Array;
  indices: Uint8Array;
  /** "#rrggbb" when the Color node coloured the shape */
  color?: string | null;
}

/** Output of the colour nodes (src/ifcwizard/colors.py). */
export interface ColoringJson {
  kind: "coloring";
  title: string;
  elements: Record<string, Record<string, string>>;
  legend: { label: string; color: string; count: number }[];
}

export interface SceneData {
  models: SceneModel[];
  previews: ScenePreview[];
  /** Node whose stage of the work is shown; null/undefined = the final state. */
  stage?: string | null;
  /**
   * Subtracted from all coordinates (metres), so models in national coordinates
   * (e.g. LV95, x = 2 600 000 m) stay exact in float32 buffers. Vectors from node
   * results must be shifted by it too.
   */
  origin?: number[];
  /** Set when the fast 3D engine (IFClite) failed and IfcOpenShell computed the view. */
  fallback?: string;
}

/** Details of an element picked in the 3D view (web.element_info). */
export interface ElementInfo {
  error?: string;
  id: number;
  ifc_class: string;
  global_id: string | null;
  name: string | null;
  description: string | null;
  type: string | null;
  container: string | null;
  materials: string[];
  psets: Record<string, Record<string, unknown>>;
}
