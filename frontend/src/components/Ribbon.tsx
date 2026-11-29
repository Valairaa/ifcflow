// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// The toolbar with all tools, organised in tabs (like the component tabs in
// Grasshopper):
//
//   [🏢 IFC] [📊 Data] [🎚 Params] [∑ Math] [☰ Lists] [⌨ Script] [⚙ Advanced]
//   ┌ File ──────────────┐┌ Query ─────────────────┐┌ Properties ───────┐
//   │ 📂 Load  ✚ New  💾 ││ 🔍 Select  ℹ Info  #  ││ 🏷 Get  ✎ Set      │
//   └────────────────────┘└────────────────────────┘└───────────────────┘
//
// Click a tool to place it in the middle of the canvas, or drag it to where
// you want it. Hover a tool to read what it does.
import { useMemo, useState } from "react";
import {
  TOOL_GROUPS,
  groupsFor,
  iconOf,
  isAvailable,
  nodesOfGroup,
  type Mode,
  type ToolGroup,
} from "../library";
import type { NodeSpec } from "../types";

/** Data type used when a tool is dragged onto the canvas. */
export const DRAG_TYPE = "application/x-ifcflow-node";

interface Props {
  specs: NodeSpec[];
  mode: Mode;
  labelOf: (spec: NodeSpec) => string;
  descriptionOf: (spec: NodeSpec) => string;
  tabLabel: (group: ToolGroup) => string;
  filterPlaceholder: string;
  onAdd: (spec: NodeSpec) => void;
}

export default function Ribbon(props: Props) {
  const { specs, labelOf, descriptionOf, tabLabel, onAdd } = props;
  const [active, setActive] = useState(TOOL_GROUPS[0].id);
  const [filter, setFilter] = useState("");
  const groups = groupsFor(props.mode, specs);
  const group = groups.find((g) => g.id === active) ?? TOOL_GROUPS[0];

  const sections = useMemo(() => {
    const all = nodesOfGroup(
      specs.filter((s) => isAvailable(s, props.mode)),
      group,
    );
    const q = filter.trim().toLowerCase();
    if (!q) return all;
    return all
      .map(([name, list]) => {
        if (name.toLowerCase().includes(q)) return [name, list] as [string, NodeSpec[]];
        const hits = list.filter((s) =>
          `${s.label} ${s.type_id} ${s.description}`.toLowerCase().includes(q),
        );
        return [name, hits] as [string, NodeSpec[]];
      })
      .filter(([, list]) => list.length > 0);
  }, [specs, group, filter, props.mode]);

  return (
    <nav className="ribbon">
      <div className="ribbon-tabs" role="tablist">
        {groups.map((g) => (
          <button
            key={g.id}
            role="tab"
            aria-selected={g.id === active}
            className={g.id === active ? "active" : ""}
            style={{ borderTopColor: g.color }}
            onClick={() => {
              setActive(g.id);
              setFilter("");
            }}
          >
            <span className="tab-icon">{g.icon}</span> {tabLabel(g)}
          </button>
        ))}
        <input
          className="ribbon-filter"
          value={filter}
          placeholder={props.filterPlaceholder}
          onChange={(e) => setFilter(e.target.value)}
        />
      </div>

      <div className="ribbon-tools">
        {sections.map(([section, list]) => (
          <section key={section} className="ribbon-section">
            <div className="ribbon-tiles">
              {list.map((spec) => (
                <button
                  key={spec.type_id}
                  className="tool-tile"
                  draggable
                  onDragStart={(e) => {
                    e.dataTransfer.setData(DRAG_TYPE, spec.type_id);
                    e.dataTransfer.effectAllowed = "copy";
                  }}
                  onClick={() => onAdd(spec)}
                  title={`${labelOf(spec)}\n\n${descriptionOf(spec)}`}
                >
                  <span className="tool-icon" style={{ color: group.color }}>
                    {iconOf(spec)}
                  </span>
                  <span className="tool-label">{labelOf(spec)}</span>
                </button>
              ))}
            </div>
            <div className="ribbon-section-name">{sectionName(section)}</div>
          </section>
        ))}
      </div>
    </nav>
  );
}

/** "IFC / Query" -> "Query" (the tab already says "IFC"); "api / pset" stays. */
function sectionName(category: string): string {
  const parts = category.split(" / ");
  return parts[0] === "api" || parts[0] === "util" ? category : parts[parts.length - 1];
}
