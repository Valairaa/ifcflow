// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Guided building: what makes sense after a node, and how a step reads as a
// sentence. The data lives in recipes/guide.json (checked by tests/test_guide.py),
// see docs/GUIDED_BUILDING.md.
import data from "../../recipes/guide.json";
import { isCompatible } from "./api";
import type { Language } from "./i18n";
import { optionLabel, portLabel } from "./i18n/nodes";
import { isAvailable, type Mode } from "./library";
import { friendlyValue } from "./words";
import type { NodeSpec } from "./types";

type StepRef = string | { type: string; from?: string; to?: string };
interface GuideStep {
  next: StepRef[];
  say: Record<Language, string>;
}
const STEPS = data.steps as Record<string, GuideStep>;

/** A suggested next node and the wire from the current node to it. */
export interface NextStep {
  spec: NodeSpec;
  from: string; // output of the current node
  to: string; // input of the new node
  /** The step a running mission asks for (shown first, highlighted). */
  recommended?: boolean;
}

const MAX_SUGGESTIONS = 6;

/**
 * The wire between two nodes: an exact type match beats a loose one ("any",
 * number -> text), otherwise the first that fits. Same rule as tests/test_guide.py.
 */
export function bestWire(
  source: NodeSpec,
  target: NodeSpec,
  from?: string,
  to?: string,
): { from: string; to: string } | null {
  let best: { score: number; from: string; to: string } | null = null;
  for (const out of source.outputs) {
    if (from && out.name !== from) continue;
    for (const inp of target.inputs) {
      if (to && inp.name !== to) continue;
      if (!isCompatible(out.type, inp.type)) continue;
      const score = out.type === inp.type ? 2 : 1;
      if (!best || score > best.score) best = { score, from: out.name, to: inp.name };
    }
  }
  return best && { from: best.from, to: best.to };
}

/**
 * What can come after this node (curated in guide.json), as far as the mode
 * offers it. `prefer`: a node type to put first and highlight (a mission's
 * goal), but only if it is one of the curated next steps here.
 */
export function nextSteps(
  spec: NodeSpec,
  specMap: Map<string, NodeSpec>,
  mode: Mode,
  prefer?: string,
): NextStep[] {
  const steps: NextStep[] = [];
  for (const ref of STEPS[spec.type_id]?.next ?? []) {
    const { type, from, to } = typeof ref === "string" ? { type: ref } : ref;
    const target = specMap.get(type);
    if (!target || target.blocked || !isAvailable(target, mode)) continue;
    const wire = bestWire(spec, target, from, to);
    if (wire) steps.push({ spec: target, ...wire });
  }
  const first = steps.findIndex((s) => s.spec.type_id === prefer);
  if (first >= 0) steps.unshift({ ...steps.splice(first, 1)[0], recommended: true });
  return steps.slice(0, MAX_SUGGESTIONS);
}

/** Does the guide know this node (has it next steps or a sentence)? */
export const isGuided = (typeId: string) => typeId in STEPS;

/**
 * A step as a sentence, e.g. "Find IfcWall". Inputs fed by a wire show as "…";
 * a node without a sentence reads as its name.
 */
export function sentence(
  spec: NodeSpec,
  values: Record<string, unknown>,
  connected: Set<string>,
  lang: Language,
  fallback: string,
): string {
  const template = STEPS[spec.type_id]?.say[lang];
  if (!template) return fallback;
  const valueOf = (port: string): string | null => {
    if (connected.has(port)) return "…";
    const value = values[port] ?? spec.inputs.find((p) => p.name === port)?.default;
    if (value === undefined || value === null || value === "") return null;
    const text = Array.isArray(value) ? value.join(", ") : String(value);
    return friendlyValue(optionLabel(text, lang), lang); // "IfcWall" reads "Wände"
  };
  // [ with {fields}]: an optional part, left out while its inputs are empty
  return template
    .replace(/\[([^\]]*)\]/g, (_, part: string) =>
      [...part.matchAll(/\{(\w+)\}/g)].every((m) => valueOf(m[1]) === null) ? "" : part,
    )
    .replace(/\{(\w+)\}/g, (_, port: string) => valueOf(port) ?? `‹${portLabel(port, lang)}›`)
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * The node upstream of `start` (itself included, nearest first) with an output
 * of exactly `type`: e.g. the model for "Set Property" after "Select Elements"
 * comes from "Load IFC" two steps back.
 */
export function upstreamSource(
  start: string,
  type: string,
  nodes: { id: string; spec: NodeSpec }[],
  edges: { source: string; target: string }[],
): { node: string; port: string } | null {
  const byId = new Map(nodes.map((n) => [n.id, n.spec]));
  const seen = new Set<string>();
  let level = [start];
  while (level.length) {
    for (const id of level) {
      const port = byId.get(id)?.outputs.find((p) => p.type === type);
      if (port) return { node: id, port: port.name };
    }
    level.forEach((id) => seen.add(id));
    level = [
      ...new Set(
        edges.filter((e) => level.includes(e.target) && !seen.has(e.source)).map((e) => e.source),
      ),
    ];
  }
  return null;
}
