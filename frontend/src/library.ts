// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The tool library: which group of the sidebar shows which nodes, in which
// colour. Groups are named after what people want to DO (find, build,
// check, ...), not after the technical module a node comes from.
//
//   Model        File · Whole model (move, merge, ...)
//   Find         Find & read
//   Build        Elements · Storeys · Types & classes
//   ...
//   IfcOpenShell (professional mode): topic › module › function, following
//                the module hierarchy of ifcopenshell.api / util and ifcpatch
//
// To add a hand-written node to the library: give its Python category one
// of the categories below (and a name in i18n/catalog.ts).
import type { NodeSpec } from "./types";
import type { TranslationKey } from "./i18n";

/** "simple" = beginner mode with the basic tools, "pro" = everything. */
export type Mode = "simple" | "pro";

export interface ToolGroup {
  id: string;
  /** Only shown in professional mode. */
  proOnly?: boolean;
  label: TranslationKey;
  /** Colours of the system palette, also used for the node header icon. */
  color: string;
  /** Python categories that belong to this group, in display order. */
  categories: string[];
}

export const TOOL_GROUPS: ToolGroup[] = [
  { id: "model", label: "grpModel", color: "#007aff", categories: ["IFC / File", "IFC / Model"] },
  { id: "find", label: "grpFind", color: "#30b0c7", categories: ["IFC / Query"] },
  {
    id: "build",
    label: "grpBuild",
    color: "#ff9500",
    categories: ["IFC / Elements", "IFC / Structure", "IFC / Classify"],
  },
  { id: "props", label: "grpProps", color: "#ff2d55", categories: ["IFC / Properties"] },
  { id: "check", label: "grpCheck", color: "#ff3b30", categories: ["IFC / Check"] },
  { id: "geometry", label: "grpGeometry", color: "#00c7be", categories: ["Geometry"] },
  { id: "vector", label: "grpVector", color: "#5ac8fa", categories: ["Vector"] },
  {
    id: "data",
    label: "grpData",
    color: "#34c759",
    categories: ["Data / Import", "Data / Table", "Data / Export", "Data / Documents"],
  },
  { id: "view", label: "grpView", color: "#ff6b6b", categories: ["View"] },
  { id: "params", label: "grpParams", color: "#5856d6", categories: ["Params"] },
  { id: "logic", label: "grpLogic", color: "#e6a700", categories: ["Logic"] },
  { id: "math", label: "grpMath", color: "#af52de", categories: ["Math"] },
  { id: "lists", label: "grpLists", color: "#a2845e", categories: ["Lists"] },
  { id: "script", label: "grpScript", color: "#636366", categories: ["Script"], proOnly: true },
];

/** The ~700 generated IfcOpenShell / IfcPatch nodes (professional mode). */
export const ADVANCED_GROUP: ToolGroup = {
  id: "ifcopenshell",
  label: "grpIfcOpenShell",
  color: "#8e8e93",
  categories: [],
  proOnly: true,
};

/** Single nodes that only professional mode offers (their group stays visible). */
const PRO_NODES = new Set([
  "ifc.get_psets",
  "ifc.global_ids",
  "data.read_json",
  "data.write_json",
  "data.list_files",
  "list.flatten",
  "list.graft",
  "geom.move",
  "patch.new_global_ids",
  "patch.change_schema",
]);

export function isAdvanced(spec: NodeSpec): boolean {
  return spec.category.startsWith("IfcOpenShell");
}

/** Is this node offered in the given mode? */
export function isAvailable(spec: NodeSpec, mode: Mode): boolean {
  if (spec.blocked) return false; // switched off by the site (e.g. scripts=off)
  if (mode === "pro") return true;
  return !PRO_NODES.has(spec.type_id) && !groupOf(spec).proOnly;
}

/** The group a node belongs to. */
export function groupOf(spec: NodeSpec): ToolGroup {
  return TOOL_GROUPS.find((g) => g.categories.includes(spec.category)) ?? ADVANCED_GROUP;
}

// --- IfcOpenShell hierarchy ---------------------------------------------------------------

/** IfcOpenShell module -> topic. Modules not listed go to "other". */
const MODULE_DOMAINS: Record<string, string> = {
  project: "structure",
  root: "structure",
  spatial: "structure",
  aggregate: "structure",
  nest: "structure",
  context: "structure",
  unit: "structure",
  owner: "structure",
  georeference: "structure",
  geolocation: "structure",
  grid: "structure",
  placement: "structure",
  boundary: "structure",
  element: "elements",
  type: "elements",
  feature: "elements",
  attribute: "elements",
  group: "elements",
  system: "elements",
  layer: "elements",
  library: "elements",
  selector: "elements",
  fm: "elements",
  geometry: "geometry",
  representation: "geometry",
  shape: "geometry",
  shape_builder: "geometry",
  profile: "geometry",
  style: "geometry",
  drawing: "geometry",
  material: "information",
  pset: "information",
  pset_template: "information",
  classification: "information",
  constraint: "information",
  document: "information",
  sequence: "planning",
  cost: "planning",
  control: "planning",
  resource: "planning",
  date: "planning",
  structural: "structural",
  alignment: "infrastructure",
  cogo: "infrastructure",
  recipes: "patch",
};
const DOMAIN_ORDER = [
  "structure",
  "elements",
  "geometry",
  "information",
  "planning",
  "structural",
  "infrastructure",
  "patch",
  "other",
];

/** "IfcOpenShell api / pset" -> { package: "api", module: "pset" }. */
export function advancedPath(spec: NodeSpec): { package: string; module: string } {
  const [left, module = ""] = spec.category.split(" / ");
  return { package: left.replace("IfcOpenShell ", ""), module };
}

/** Does a generated node change the model (api, patch) or only read it (util)? */
export function changesModel(spec: NodeSpec): boolean {
  return advancedPath(spec).package !== "util";
}

// --- The tree shown in the sidebar ----------------------------------------------------------

/** One branch of the library: a group, a section or an IfcOpenShell module. */
export interface LibraryBranch {
  id: string;
  /** Translation key (groups) or raw key looked up in i18n/catalog.ts. */
  name:
    | { kind: "group"; key: TranslationKey }
    | { kind: "category" | "domain" | "module"; key: string };
  group: ToolGroup;
  specs: NodeSpec[];
  children: LibraryBranch[];
}

/** Number of tools in a branch and all its sub-branches. */
export function countTools(branch: LibraryBranch): number {
  return branch.specs.length + branch.children.reduce((sum, c) => sum + countTools(c), 0);
}

/** The whole library for the given mode. Groups without a tool are left out. */
export function buildLibrary(specs: NodeSpec[], mode: Mode): LibraryBranch[] {
  const available = specs.filter((s) => isAvailable(s, mode));
  const tree: LibraryBranch[] = [];
  for (const group of TOOL_GROUPS) {
    const children = group.categories
      .map((category) => ({
        id: `${group.id}/${category}`,
        name: { kind: "category" as const, key: category },
        group,
        specs: available.filter((s) => s.category === category),
        children: [],
      }))
      .filter((c) => c.specs.length > 0);
    if (children.length === 0) continue;
    // A group with one section shows its tools directly (no extra level).
    const flat = children.length === 1;
    tree.push({
      id: group.id,
      name: { kind: "group", key: group.label },
      group,
      specs: flat ? children[0].specs : [],
      children: flat ? [] : children,
    });
  }

  const advanced = available.filter(isAdvanced);
  if (advanced.length > 0) {
    const domains = new Map<string, Map<string, NodeSpec[]>>();
    for (const spec of advanced) {
      const { module } = advancedPath(spec);
      const domain = MODULE_DOMAINS[module] ?? "other";
      if (!domains.has(domain)) domains.set(domain, new Map());
      const modules = domains.get(domain)!;
      modules.set(module, [...(modules.get(module) ?? []), spec]);
    }
    const group = ADVANCED_GROUP;
    tree.push({
      id: group.id,
      name: { kind: "group", key: group.label },
      group,
      specs: [],
      children: DOMAIN_ORDER.filter((d) => domains.has(d)).map((domain) => {
        const modules: LibraryBranch[] = [...domains.get(domain)!.entries()]
          .sort(([a], [b]) => a.localeCompare(b))
          .map(([module, list]) => ({
            id: `${group.id}/${domain}/${module}`,
            name: { kind: "module", key: module },
            group,
            // reading functions first, then the ones that change the model
            specs: [...list].sort(
              (a, b) =>
                Number(changesModel(a)) - Number(changesModel(b)) || a.label.localeCompare(b.label),
            ),
            children: [],
          }));
        // A topic with one module shows its tools directly (no extra level).
        const flat = modules.length === 1;
        const branch: LibraryBranch = {
          id: `${group.id}/${domain}`,
          name: { kind: "domain", key: domain },
          group,
          specs: flat ? modules[0].specs : [],
          children: flat ? [] : modules,
        };
        return branch;
      }),
    });
  }
  return tree;
}
