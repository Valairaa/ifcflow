// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Guided building: what makes sense after and before a node, and how a step
// reads as a sentence. Curated for the core nodes in recipes/guide.json (checked
// by tests/test_guide.py); for all nodes computed at build time into
// wheels/related.json (src/ifcwizard/related.py). See docs/GUIDED_BUILDING.md.
import data from "../../recipes/guide.json";
import { isCompatible } from "./api";
import { betweenSteps } from "./between";
import type { Language } from "./i18n";
import { optionLabel, portLabel } from "./i18n/nodes";
import { isAvailable, type Mode } from "./library";
import { friendlyValue } from "./words";
import type { NodeSpec, PortSpec } from "./types";

type StepRef =
  string | { type: string; from?: string; to?: string; values?: Record<string, unknown> };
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
  /** Inputs of the new node to fill in; "{port}" = that input of the current node. */
  values?: Record<string, unknown>;
  /** Heading it is listed under, e.g. the input it fills ("What comes before?"). */
  group?: string;
  /** Inserted into a wire: the new node's input that takes the wire over (see between.ts). */
  via?: string;
}

/** Per node type: next [[type, output, input]] and before {input: [[type, output]]}. */
export type Related = Record<
  string,
  { next: [string, string, string][]; before: Record<string, [string, string][]> }
>;

const MAX_SUGGESTIONS = 6;
const MAX_BEFORE_INPUTS = 3; // more open inputs would make a long list
const OPTIONAL = { en: "optional", de: "optional", fr: "facultatif" };
const BETWEEN = { en: "insert in between", de: "dazwischen einfügen", fr: "insérer entre" };

/** wheels/related.json, written when the web wheel is built (empty if missing). */
export async function loadRelated(): Promise<Related> {
  try {
    const url = new URL("wheels/related.json", new URL(import.meta.env.BASE_URL, location.href));
    const response = await fetch(url);
    return response.ok ? ((await response.json()) as Related) : {};
  } catch {
    return {}; // no hints for the other nodes, the curated ones still work
  }
}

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

const offered = (spec: NodeSpec | undefined, mode: Mode): spec is NodeSpec =>
  Boolean(spec && !spec.blocked && isAvailable(spec, mode));

/**
 * What can come after this node: the curated steps of guide.json first, then
 * the computed ones of related.json, as far as the mode offers them.
 * `prefer`: a node type to put first and highlight (a mission's goal), but
 * only if it is one of the next steps here.
 */
export function nextSteps(
  spec: NodeSpec,
  specMap: Map<string, NodeSpec>,
  mode: Mode,
  related: Related,
  prefer?: string,
): NextStep[] {
  const steps: NextStep[] = [];
  const refs: StepRef[] = [
    ...(STEPS[spec.type_id]?.next ?? []),
    ...(related[spec.type_id]?.next ?? []).map(([type, from, to]) => ({ type, from, to })),
  ];
  for (const ref of refs) {
    const { type, from, to, values } = typeof ref === "string" ? { type: ref } : ref;
    const target = specMap.get(type);
    if (!offered(target, mode) || steps.some((s) => s.spec.type_id === type)) continue;
    const wire = bestWire(spec, target, from, to);
    if (wire) steps.push({ spec: target, ...wire, values });
  }
  const first = steps.findIndex((s) => s.spec.type_id === prefer);
  if (first >= 0) steps.unshift({ ...steps.splice(first, 1)[0], recommended: true });
  return steps.slice(0, MAX_SUGGESTIONS);
}

/**
 * What can come before this node: for each open input (required ones first) the
 * nodes that deliver it, for each wired input the steps that fit in between.
 * In a step, `from` is the new node's output and `to` this node's input.
 * `wired`: per wired input, the next steps of its source (see between.ts).
 * `optional`: also open inputs the node runs without.
 */
export function beforeSteps(
  spec: NodeSpec,
  specMap: Map<string, NodeSpec>,
  mode: Mode,
  related: Related,
  wired: Map<string, NextStep[]>,
  lang: Language,
  optional: boolean,
): NextStep[] {
  const before = related[spec.type_id]?.before ?? {};
  // open required inputs first, then the wires, then open optional ones
  const rank = (p: PortSpec) => (wired.has(p.name) ? 1 : p.optional ? 2 : 0);
  const inputs = spec.inputs
    .filter((p) => (wired.has(p.name) ? true : before[p.name] && (optional || !p.optional)))
    .sort((a, b) => rank(a) - rank(b))
    .slice(0, MAX_BEFORE_INPUTS);
  return inputs.flatMap((port) => {
    const label = portLabel(port.name, lang);
    const after = wired.get(port.name);
    if (after) return betweenSteps(after, port, spec.type_id, `${label} (${BETWEEN[lang]})`);
    return before[port.name]
      .filter(([type]) => offered(specMap.get(type), mode))
      .map(([type, from]) => ({
        spec: specMap.get(type)!,
        from,
        to: port.name,
        group: label + (port.optional ? ` (${OPTIONAL[lang]})` : ""),
      }));
  });
}

/**
 * Preset inputs of a new node: "{pset}.{property}" becomes the values the
 * current node has (typed in or its defaults), e.g. "Pset_WallCommon.FireRating".
 */
export function presetValues(
  values: Record<string, unknown>,
  spec: NodeSpec,
  given: Record<string, unknown>,
): Record<string, unknown> {
  const valueOf = (port: string) =>
    String(given[port] ?? spec.inputs.find((p) => p.name === port)?.default ?? "");
  const fill = (value: unknown): unknown =>
    Array.isArray(value)
      ? value.map(fill)
      : typeof value === "string"
        ? value.replace(/\{(\w+)\}/g, (_, port: string) => valueOf(port))
        : value;
  return Object.fromEntries(Object.entries(values).map(([port, value]) => [port, fill(value)]));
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
