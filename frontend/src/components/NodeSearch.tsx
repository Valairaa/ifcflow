// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Quick search popup (opens on double-click, when a wire is dropped on empty
// canvas, or centred like a spotlight with ⌘K / Ctrl+K). Type to filter,
// ↑/↓ to choose, Enter to add, Esc to close.
//
// When opened from a wire, only nodes with a compatible port are shown.
import { useEffect, useMemo, useRef, useState } from "react";
import { isCompatible } from "../api";
import { Search } from "lucide-react";
import { IconTile, nodeIcon } from "../icons";
import { groupOf, isAdvanced, isAvailable, type Mode } from "../library";
import type { NodeSpec } from "../types";

/** Set when the search was opened by dropping a wire. */
export interface WireFilter {
  portType: string;
  /** "source": wire started at an output -> we need a node with a matching INPUT. */
  from: "source" | "target";
}

interface Props {
  specs: NodeSpec[];
  /** null = centred at the top of the window (spotlight). */
  screenPosition: { x: number; y: number } | null;
  categoryOf: (spec: NodeSpec) => string;
  filter: WireFilter | null;
  placeholder: string;
  noResults: string;
  labelOf: (spec: NodeSpec) => string;
  mode: Mode;
  onPick: (spec: NodeSpec) => void;
  onClose: () => void;
}

const MAX_RESULTS = 60;

export default function NodeSearch(props: Props) {
  const { specs, screenPosition, filter, onPick, onClose } = props;
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => inputRef.current?.focus(), []);

  const { labelOf } = props;
  const matches = useMemo(
    () => rankSpecs(specs, query, filter, labelOf, props.mode),
    [specs, query, filter, labelOf, props.mode],
  );

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") setActive((i) => Math.min(i + 1, matches.length - 1));
    else if (e.key === "ArrowUp") setActive((i) => Math.max(i - 1, 0));
    else if (e.key === "Enter" && matches[active]) onPick(matches[active]);
    else if (e.key === "Escape") onClose();
    else return;
    e.preventDefault();
  };

  return (
    <div
      className={`node-search ${screenPosition ? "" : "spotlight"}`}
      style={screenPosition ? { left: screenPosition.x, top: screenPosition.y } : undefined}
    >
      <Search className="search-icon" size={16} />
      <input
        ref={inputRef}
        value={query}
        placeholder={props.placeholder}
        onChange={(e) => {
          setQuery(e.target.value);
          setActive(0);
        }}
        onKeyDown={onKeyDown}
        onBlur={() => setTimeout(onClose, 150)} // let a click on a result land first
      />
      <ul>
        {matches.length === 0 && <li className="empty">{props.noResults}</li>}
        {matches.map((spec, index) => (
          <li
            key={spec.type_id}
            className={index === active ? "active" : ""}
            onMouseEnter={() => setActive(index)}
            onMouseDown={(e) => {
              e.preventDefault();
              onPick(spec);
            }}
            title={spec.description}
          >
            <IconTile
              icon={nodeIcon(spec, groupOf(spec).id)}
              color={groupOf(spec).color}
              size={20}
            />
            <span className="result-name">{labelOf(spec)}</span>
            <small>{props.categoryOf(spec)}</small>
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * Simple ranking: label starts with query > label contains > id/category contains.
 * Hand-written nodes (not "IfcOpenShell …") come first on ties, they are friendlier.
 */
export function rankSpecs(
  specs: NodeSpec[],
  query: string,
  filter: WireFilter | null,
  labelOf: (spec: NodeSpec) => string,
  mode: Mode,
): NodeSpec[] {
  const q = query.trim().toLowerCase();
  const scored: { spec: NodeSpec; score: number }[] = [];
  for (const spec of specs) {
    if (filter && !hasCompatiblePort(spec, filter)) continue;
    // Keep it simple: the ~650 advanced IfcOpenShell nodes only show up when typing.
    if (!q && isAdvanced(spec)) continue;
    if (!isAvailable(spec, mode)) continue; // simple mode: basic tools only
    // Search the translated AND the English name, so "wand" and "wall" both work.
    const label = `${labelOf(spec)} ${spec.label}`.toLowerCase();
    const haystack = `${spec.type_id} ${spec.category} ${spec.description}`.toLowerCase();
    let score: number;
    if (!q) score = 1;
    else if (label.startsWith(q)) score = 4;
    else if (label.includes(q)) score = 3;
    else if (spec.type_id.toLowerCase().includes(q)) score = 2;
    else if (haystack.includes(q)) score = 1;
    else continue;
    if (!isAdvanced(spec)) score += 0.5;
    scored.push({ spec, score });
  }
  scored.sort((a, b) => b.score - a.score || a.spec.label.localeCompare(b.spec.label));
  return scored.slice(0, MAX_RESULTS).map((s) => s.spec);
}

/** Does this node have a port that the dropped wire can connect to? */
export function firstCompatiblePort(spec: NodeSpec, filter: WireFilter): string | undefined {
  if (filter.from === "source") {
    return spec.inputs.find((p) => isCompatible(filter.portType, p.type))?.name;
  }
  return spec.outputs.find((p) => isCompatible(p.type, filter.portType))?.name;
}

function hasCompatiblePort(spec: NodeSpec, filter: WireFilter): boolean {
  return firstCompatiblePort(spec, filter) !== undefined;
}
