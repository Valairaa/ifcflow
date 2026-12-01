// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The tool library in the left sidebar:
//
//   ┌──────────────────────────┐
//   │ 🔍 Search tools      ⌘K  │   typing shows the best matches of ALL tools
//   │ ▾ [■] Model           9  │   groups named after what you want to do
//   │     FILE                 │
//   │     [■] Load IFC         │   click = add in the middle of the canvas,
//   │     [■] Save IFC         │   drag = add where you drop it
//   │ ▸ [■] Find            4  │
//   │ ▸ [■] IfcOpenShell  700  │   professional mode: topic › module › tool
//   └──────────────────────────┘
import { ChevronRight, LoaderCircle, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { GROUP_ICONS, IconTile, nodeIcon } from "../icons";
import {
  buildLibrary,
  changesModel,
  countTools,
  groupOf,
  isAdvanced,
  type LibraryBranch,
  type Mode,
} from "../library";
import type { NodeSpec } from "../types";
import { rankSpecs } from "./NodeSearch";

/** Data type used when a tool is dragged onto the canvas. */
export const DRAG_TYPE = "application/x-ifcwizard-node";

interface Props {
  specs: NodeSpec[];
  mode: Mode;
  labelOf: (spec: NodeSpec) => string;
  descriptionOf: (spec: NodeSpec) => string;
  branchName: (branch: LibraryBranch) => string;
  texts: { search: string; noResults: string; reads: string; changes: string; loading: string };
  onAdd: (spec: NodeSpec) => void;
}

export default function Library(props: Props) {
  const { specs, mode, labelOf } = props;
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<Set<string>>(() => new Set(["model"]));
  const tree = useMemo(() => buildLibrary(specs, mode), [specs, mode]);
  const hits = useMemo(
    () => (query.trim() ? rankSpecs(specs, query, null, labelOf, mode) : []),
    [specs, query, labelOf, mode],
  );

  const toggle = (id: string) =>
    setOpen((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  return (
    <aside className="sidebar library" aria-label="Library">
      <label className="search-field">
        <Search size={14} />
        <input
          id="library-search"
          value={query}
          placeholder={props.texts.search}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Escape") setQuery("");
            if (e.key === "Enter" && hits[0]) props.onAdd(hits[0]);
          }}
        />
        <kbd>⌘K</kbd>
      </label>

      <div className="library-scroll">
        {specs.length === 0 && (
          <p className="library-empty">
            <LoaderCircle className="spin" size={14} /> {props.texts.loading}
          </p>
        )}
        {query.trim() ? (
          hits.length === 0 ? (
            <p className="library-empty">{props.texts.noResults}</p>
          ) : (
            <ul className="tool-list">
              {hits.map((spec) => (
                <ToolRow key={spec.type_id} spec={spec} {...props} />
              ))}
            </ul>
          )
        ) : (
          tree.map((branch) => (
            <Branch
              key={branch.id}
              branch={branch}
              depth={0}
              open={open}
              toggle={toggle}
              {...props}
            />
          ))
        )}
      </div>
    </aside>
  );
}

function Branch(
  props: Props & {
    branch: LibraryBranch;
    depth: number;
    open: Set<string>;
    toggle: (id: string) => void;
  },
) {
  const { branch, depth, open, toggle } = props;
  const isOpen = open.has(branch.id);
  const name = props.branchName(branch);

  // Sections inside a group are always open, like headings in a list.
  if (branch.name.kind === "category") {
    return (
      <section className="library-section">
        <h4>{name}</h4>
        <ul className="tool-list">
          {branch.specs.map((spec) => (
            <ToolRow key={spec.type_id} spec={spec} {...props} />
          ))}
        </ul>
      </section>
    );
  }

  return (
    <div className={`branch depth-${depth}`}>
      <button
        className={`branch-row ${isOpen ? "open" : ""}`}
        aria-expanded={isOpen}
        onClick={() => toggle(branch.id)}
      >
        <ChevronRight className="chevron" size={13} />
        {depth === 0 && <IconTile icon={GROUP_ICONS[branch.group.id]} color={branch.group.color} />}
        <span className="branch-name">{name}</span>
        <span className="count">{countTools(branch)}</span>
      </button>
      {isOpen && (
        <div className="branch-children">
          {branch.specs.length > 0 && (
            <ul className="tool-list">
              {branch.specs.map((spec) => (
                <ToolRow key={spec.type_id} spec={spec} {...props} />
              ))}
            </ul>
          )}
          {branch.children.map((child) => (
            <Branch key={child.id} {...props} branch={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}

function ToolRow({ spec, labelOf, descriptionOf, texts, onAdd }: Props & { spec: NodeSpec }) {
  const group = groupOf(spec);
  return (
    <li>
      <button
        className="tool-row"
        draggable
        onDragStart={(e) => {
          e.dataTransfer.setData(DRAG_TYPE, spec.type_id);
          e.dataTransfer.effectAllowed = "copy";
        }}
        onClick={() => onAdd(spec)}
        title={descriptionOf(spec)}
      >
        <IconTile icon={nodeIcon(spec, group.id)} color={group.color} size={20} />
        <span className="tool-name">{labelOf(spec)}</span>
        {isAdvanced(spec) && (
          <span className={`tag ${changesModel(spec) ? "tag-edit" : "tag-read"}`}>
            {changesModel(spec) ? texts.changes : texts.reads}
          </span>
        )}
      </button>
    </li>
  );
}
