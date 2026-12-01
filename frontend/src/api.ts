// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Converts between the React Flow state (what the canvas shows) and the
// graph JSON file format (what Python runs and what is saved/downloaded).
// The engine itself lives in ./engine/.
import type { Edge, Node } from "@xyflow/react";
import type { FlowNodeData, GraphJson, NodeSpec } from "./types";

export type FlowNode = Node<FlowNodeData, "ifc">;

/** React Flow state -> graph JSON (for running and saving). */
export function toGraphJson(
  nodes: FlowNode[],
  edges: Edge[],
  frames: NonNullable<GraphJson["frames"]> = [],
): GraphJson {
  return {
    ...(frames.length
      ? {
          frames: frames.map(({ id, title, color, x, y, width, height }) => ({
            id,
            title,
            color,
            x: Math.round(x),
            y: Math.round(y),
            width: Math.round(width),
            height: Math.round(height),
          })),
        }
      : {}),
    format_version: 1,
    nodes: nodes.map((n) => ({
      id: n.id,
      type: n.data.spec.type_id,
      values: n.data.values,
      position: { x: Math.round(n.position.x), y: Math.round(n.position.y) },
      enabled: n.data.enabled,
    })),
    edges: edges.map((e) => ({
      source: e.source,
      source_port: e.sourceHandle ?? "",
      target: e.target,
      target_port: e.targetHandle ?? "",
    })),
  };
}

/** Graph JSON -> React Flow state (when opening a file). Unknown node types are dropped. */
export function fromGraphJson(
  graph: GraphJson,
  specs: Map<string, NodeSpec>,
): { nodes: FlowNode[]; edges: Edge[]; missing: string[] } {
  const missing: string[] = [];
  const nodes: FlowNode[] = [];
  for (const n of graph.nodes) {
    const spec = specs.get(n.type);
    if (!spec) {
      missing.push(n.type);
      continue;
    }
    nodes.push({
      id: n.id,
      type: "ifc",
      position: n.position,
      data: { spec, values: n.values ?? {}, enabled: n.enabled ?? true },
    });
  }
  const ids = new Set(nodes.map((n) => n.id));
  const edges: Edge[] = graph.edges
    .filter((e) => ids.has(e.source) && ids.has(e.target))
    .map((e) => edgeFromPorts(e.source, e.source_port, e.target, e.target_port, specs, nodes));
  return { nodes, edges, missing };
}

/** Create a wire, coloured by the type of the output port. */
export function edgeFromPorts(
  source: string,
  sourcePort: string,
  target: string,
  targetPort: string,
  specs: Map<string, NodeSpec>,
  nodes: FlowNode[],
): Edge {
  const sourceNode = nodes.find((n) => n.id === source);
  const port = sourceNode
    ? specs.get(sourceNode.data.spec.type_id)?.outputs.find((p) => p.name === sourcePort)
    : undefined;
  return {
    id: `${source}.${sourcePort}->${target}.${targetPort}`,
    source,
    sourceHandle: sourcePort,
    target,
    targetHandle: targetPort,
    style: { stroke: port?.color ?? "#9e9e9e", strokeWidth: 2 },
  };
}

/** Same rule as is_compatible() in src/ifcwizard/core/types.py. */
export function isCompatible(sourceType: string, targetType: string): boolean {
  if (sourceType === "any" || targetType === "any") return true;
  if (sourceType === targetType) return true;
  return targetType === "string" && (sourceType === "number" || sourceType === "boolean");
}
