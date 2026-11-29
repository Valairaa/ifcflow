// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// TypeScript versions of the JSON the Python backend sends and receives.
// Keep in sync with: src/ifcflow/core/node.py (spec), core/graph.py (graph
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
}

/** Result of one node after a run (from serialize.result_to_json). */
export interface NodeResultJson {
  status: "ok" | "error" | "skipped" | "disabled";
  error: string | null;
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
