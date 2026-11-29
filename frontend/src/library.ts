// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// The tool catalogue: which tab of the toolbar ("ribbon") shows which nodes,
// with which symbol and colour. Like the component tabs in Grasshopper, but
// with our own simple symbols (no icons from other products).
//
// To add a new hand-written node to the toolbar: give its Python category one
// of the categories below, and optionally add a symbol in NODE_ICONS.
import type { NodeSpec } from "./types";
import type { TranslationKey } from "./i18n";

/** "simple" = beginner mode with the basic tools, "pro" = everything. */
export type Mode = "simple" | "pro";

export interface ToolGroup {
  id: string;
  /** Only shown in professional mode. */
  proOnly?: boolean;
  label: TranslationKey; // tab name (translated)
  icon: string;
  color: string; // used for the tab and the node header
  /** Python categories that belong to this tab, in display order. */
  categories: string[];
}

export const TOOL_GROUPS: ToolGroup[] = [
  {
    id: "ifc",
    label: "tabIfc",
    icon: "🏢",
    color: "#e53935",
    categories: ["IFC / File", "IFC / Query", "IFC / Elements", "IFC / Properties", "IFC / Check"],
  },
  {
    id: "data",
    label: "tabData",
    icon: "📊",
    color: "#00897b",
    categories: ["Data / Import", "Data / Table", "Data / Export", "Data / Documents"],
  },
  {
    id: "geometry",
    label: "tabGeometry",
    icon: "🧊",
    color: "#00acc1",
    categories: ["Geometry"],
  },
  { id: "params", label: "tabParams", icon: "🎚", color: "#1e88e5", categories: ["Params"] },
  { id: "math", label: "tabMath", icon: "∑", color: "#5e35b1", categories: ["Math"] },
  { id: "lists", label: "tabLists", icon: "☰", color: "#6d4c41", categories: ["Lists"] },
  {
    id: "script",
    label: "tabScript",
    icon: "⌨",
    color: "#455a64",
    categories: ["Script"],
    proOnly: true,
  },
];

/** Tab for the ~650 generated IfcOpenShell nodes (for advanced users). */
export const ADVANCED_GROUP: ToolGroup = {
  id: "advanced",
  label: "tabAdvanced",
  icon: "⚙",
  color: "#757575",
  categories: [],
  proOnly: true,
};

/** Single nodes that only professional mode offers (their tab stays visible). */
const PRO_NODES = new Set([
  "ifc.get_psets",
  "ifc.global_ids",
  "data.read_json",
  "data.write_json",
  "data.list_files",
  "list.flatten",
  "list.graft",
  "geom.move",
]);

/** Is this node offered in the given mode? */
export function isAvailable(spec: NodeSpec, mode: Mode): boolean {
  if (spec.blocked) return false; // switched off by the site (e.g. scripts=off)
  if (mode === "pro") return true;
  return !PRO_NODES.has(spec.type_id) && !groupOf(spec).proOnly;
}

/** Tabs shown in the given mode (tabs without any available tool are left out). */
export function groupsFor(mode: Mode, specs: NodeSpec[] = []): ToolGroup[] {
  const available = specs.filter((s) => isAvailable(s, mode));
  return [...TOOL_GROUPS, ADVANCED_GROUP].filter(
    (g) =>
      (mode === "pro" || !g.proOnly) &&
      (specs.length === 0 || nodesOfGroup(available, g).length > 0),
  );
}

/** Symbols for single nodes. Nodes without an entry use their tab's symbol. */
export const NODE_ICONS: Record<string, string> = {
  "ifc.load": "📂",
  "ifc.new": "✚",
  "ifc.save": "💾",
  "ifc.select": "🔍",
  "ifc.element_info": "ℹ",
  "ifc.global_ids": "#",
  "ifc.get_property": "🏷",
  "ifc.get_psets": "🗂",
  "ifc.set_property": "✎",
  "ifc.set_psets": "🗃",
  "ifc.quantities": "📐",
  "ifc.get_attribute": "🔤",
  "ifc.set_attribute": "✏",
  "ifc.create_project": "🏗",
  "ifc.storeys": "🏬",
  "ifc.contents": "📦",
  "ifc.assign_container": "⇅",
  "ifc.create_type": "🧬",
  "ifc.assign_type": "🔖",
  "ifc.assign_material": "🪵",
  "ifc.add_classification": "🔢",
  "ifc.get_classification": "🔎",
  "ifc.create_element": "🧱",
  "ifc.deconstruct": "🧩",
  "ifc.remove_elements": "🗑",
  "check.clash": "💥",
  "geom.from_element": "🧊",
  "geom.box": "⬛",
  "geom.boolean": "◩",
  "geom.move": "↔",
  "geom.info": "📏",
  "data.read_table": "📥",
  "data.table": "📋",
  "data.apply_rules": "⚖",
  "data.read_json": "{ }",
  "data.list_files": "🗃",
  "data.column": "▥",
  "data.elements_to_table": "▦",
  "data.match_table": "🔗",
  "data.write_table": "📤",
  "data.write_json": "⤓",
  "data.link_document": "📎",
  "params.number": "🎚",
  "params.text": "T",
  "params.boolean": "◐",
  "params.panel": "🗒",
  "math.operation": "±",
  "math.compare": "≷",
  "list.length": "#",
  "list.item": "①",
  "list.flatten": "⇊",
  "list.graft": "⇉",
  "list.filter": "⧩",
  "script.python": "🐍",
};

export function isAdvanced(spec: NodeSpec): boolean {
  return spec.category.startsWith("IfcOpenShell");
}

/** The tab a node belongs to. */
export function groupOf(spec: NodeSpec): ToolGroup {
  return TOOL_GROUPS.find((g) => g.categories.includes(spec.category)) ?? ADVANCED_GROUP;
}

export function iconOf(spec: NodeSpec): string {
  return NODE_ICONS[spec.type_id] ?? groupOf(spec).icon;
}

/** Nodes of a tab, grouped by category (keeps the order defined above). */
export function nodesOfGroup(specs: NodeSpec[], group: ToolGroup): [string, NodeSpec[]][] {
  if (group.id === ADVANCED_GROUP.id) {
    // "IfcOpenShell api / pset" -> section "api / pset"
    const sections = new Map<string, NodeSpec[]>();
    for (const spec of specs.filter(isAdvanced)) {
      const section = spec.category.replace("IfcOpenShell ", "");
      sections.set(section, [...(sections.get(section) ?? []), spec]);
    }
    return [...sections.entries()].sort(([a], [b]) => a.localeCompare(b));
  }
  return group.categories
    .map(
      (category) =>
        [category, specs.filter((s) => s.category === category)] as [string, NodeSpec[]],
    )
    .filter(([, list]) => list.length > 0);
}
