// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The learning landscape: missions on the sample building. The data lives in
// recipes/missions.json (every mission is proven solvable by tests/test_missions.py).
import data from "../../recipes/missions.json";
import { itemCount } from "./components/FlowNode";
import type { Language } from "./i18n";
import { portLabel } from "./i18n/nodes";
import type { GraphJson, NodeResultJson, NodeSpec } from "./types";

type Text = Record<Language, string>;
type Edge = [string, string, string, string];

export interface MissionCheck {
  type: string;
  port: string;
  min?: number;
  values?: Record<string, string>;
}

export interface Mission {
  id: string;
  title: Text;
  story: Text;
  goal: Text;
  hint: Text;
  done: Text;
  graph: { nodes: { id: string; type: string; values: Record<string, unknown> }[]; edges: Edge[] };
  check: MissionCheck;
}

export interface Region {
  id: string;
  color: string;
  title: Text;
  text: Text;
  missions: string[];
}

export const NARRATOR = data.narrator as { name: string; role: Text };
export const INTRO = data.intro as Text;
export const REGIONS = data.regions as Region[];
export const MISSIONS: Record<string, Mission> = Object.fromEntries(
  Object.entries(data.missions).map(([id, m]) => [id, { id, ...(m as Omit<Mission, "id">) }]),
);
/** All missions in landscape order. */
export const MISSION_ORDER = REGIONS.flatMap((r) => r.missions);

/** The mission's first steps as a graph, left to right. */
export function missionGraph(mission: Mission): GraphJson {
  return {
    format_version: 1,
    nodes: mission.graph.nodes.map((n, i) => ({
      id: n.id,
      type: n.type,
      values: { ...n.values },
      position: { x: i * 320, y: 0 },
      enabled: true,
    })),
    edges: mission.graph.edges.map(([source, source_port, target, target_port]) => ({
      source,
      source_port,
      target,
      target_port,
    })),
  };
}

/** How much an output holds: a list its items, a number itself, anything else 1 or 0. */
function amount(value: unknown): number {
  const count = itemCount(value);
  if (count !== null) return count;
  if (typeof value === "number") return value;
  if (typeof value === "boolean") return Number(value);
  return value ? 1 : 0;
}

/** Is the mission's goal reached? Same rule as tests/test_missions.py. */
export function isSolved(
  check: MissionCheck,
  nodes: { id: string; data: { spec: NodeSpec; values: Record<string, unknown> } }[],
  results: Record<string, NodeResultJson>,
): boolean {
  return nodes.some((node) => {
    const { spec, values } = node.data;
    if (spec.type_id !== check.type || results[node.id]?.status !== "ok") return false;
    // a value not typed in is the input's default (e.g. "IfcWall" of Select Elements)
    const valueOf = (port: string) =>
      values[port] ?? spec.inputs.find((p) => p.name === port)?.default ?? "";
    const fits = Object.entries(check.values ?? {}).every(([port, wanted]) =>
      String(valueOf(port)).toLowerCase().includes(wanted.toLowerCase()),
    );
    return fits && amount(results[node.id].outputs[check.port]) >= (check.min ?? 1);
  });
}

/**
 * A mission text with the names the editor shows: {ifc.select} -> the node's
 * name, {port:value} -> the input's name (both in the user's language).
 */
export function missionText(
  text: string,
  typeLabel: (typeId: string) => string,
  lang: Language,
): string {
  return text
    .replace(/\{port:(\w+)\}/g, (_, port: string) => portLabel(port, lang))
    .replace(/\{([a-z_]+\.[a-z_.]+)\}/g, (_, typeId: string) => typeLabel(typeId));
}

const KEY = "ifcwizard.missions";

/** Missions done in this browser. */
export function loadProgress(): string[] {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(saved) ? saved.filter((id) => id in MISSIONS) : [];
  } catch {
    return [];
  }
}

export function saveProgress(done: string[]): void {
  localStorage.setItem(KEY, JSON.stringify([...new Set(done)]));
}

/** The first mission not done yet (the one the landscape points at). */
export const nextMission = (done: string[]) => MISSION_ORDER.find((id) => !done.includes(id));
