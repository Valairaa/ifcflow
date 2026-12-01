// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// A node output, shown so people can read it (in the info panel):
//
//   elements        ->  IfcWall  Wall South        (one row per element)
//   list of rows    ->  a small table (Excel-like)
//   model / shape   ->  "IFC4 model", "Shape · 2.4 m³ · 12 triangles"
//   vector          ->  ↗ 0, 0, 1
//   anything else   ->  formatted JSON
//
// The JSON comes from src/ifcwizard/serialize.py.
import { Box, FileBox, MoveUpRight } from "lucide-react";
import { useEditor } from "./EditorContext";

type Json = unknown;
const MAX_ROWS = 50;

function isRecord(value: Json): value is Record<string, Json> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
const isKind = (value: Json, kind: string) => isRecord(value) && value.kind === kind;

export default function ValueView({ value }: { value: Json }) {
  if (value === null || value === undefined) return <span className="muted">—</span>;
  if (typeof value !== "object") return <span className="value-plain">{String(value)}</span>;

  if (isKind(value, "ifc_file"))
    return (
      <span className="value-chip">
        <FileBox size={14} /> {String((value as Record<string, Json>).schema)} model
      </span>
    );
  if (isKind(value, "geometry")) {
    const v = value as Record<string, Json>;
    return (
      <span className="value-chip">
        <Box size={14} /> {Number(v.volume).toFixed(3)} m³ · {String(v.triangles)} triangles
      </span>
    );
  }
  if (isKind(value, "element")) return <ElementList items={[value]} />;
  if (isKind(value, "vector")) return <VectorChip value={value as Record<string, Json>} />;
  if (isKind(value, "coloring")) {
    const legend = (value as { legend: { label: string; color: string; count: number }[] }).legend;
    return (
      <div className="value-chips">
        {legend.map((entry) => (
          <span className="value-chip" key={entry.label}>
            <span className="swatch" style={{ background: entry.color }} /> {entry.label} ·{" "}
            {entry.count}
          </span>
        ))}
      </div>
    );
  }

  if (Array.isArray(value)) {
    const items = value.filter((v) => typeof v !== "string" || !v.startsWith("… "));
    const more = value.length - items.length > 0 ? String(value[value.length - 1]) : null;
    if (items.length > 0 && items.every((v) => isKind(v, "element")))
      return <ElementList items={items} more={more} />;
    if (items.length > 0 && items.every((v) => isKind(v, "vector")))
      return (
        <div className="value-chips">
          {items.slice(0, MAX_ROWS).map((v, i) => (
            <VectorChip key={i} value={v as Record<string, Json>} />
          ))}
        </div>
      );
    if (items.length > 0 && items.every((v) => isRecord(v) && !("kind" in v)))
      return <RowTable rows={items as Record<string, Json>[]} more={more} />;
  }
  return <pre>{JSON.stringify(value, null, 2)}</pre>;
}

const round = (n: Json) => Number(Number(n).toFixed(3));

function VectorChip({ value }: { value: Record<string, Json> }) {
  return (
    <span className="value-chip">
      <MoveUpRight size={13} /> {round(value.x)}, {round(value.y)}, {round(value.z)}
    </span>
  );
}

function ElementList({ items, more }: { items: Json[]; more?: string | null }) {
  return (
    <ul className="element-list">
      {items.slice(0, MAX_ROWS).map((item, index) => {
        const e = item as Record<string, Json>;
        return (
          <li key={`${String(e.id)}-${index}`} title={String(e.global_id ?? "")}>
            <span className="ifc-class">{String(e.ifc_class)}</span>
            <span className="element-name">{e.name ? String(e.name) : `#${String(e.id)}`}</span>
          </li>
        );
      })}
      {items.length > MAX_ROWS && <li className="muted">… {items.length - MAX_ROWS}</li>}
      {more && <li className="muted">{more}</li>}
    </ul>
  );
}

function RowTable({ rows, more }: { rows: Record<string, Json>[]; more?: string | null }) {
  const { focusGlobalIds } = useEditor();
  const columns = [...new Set(rows.flatMap((r) => Object.keys(r)))].slice(0, 8);
  // Rows with GlobalIds (e.g. the clash list): a click shows those elements in 3D.
  const idColumns = Object.keys(rows[0] ?? {}).filter((c) =>
    /globalid$/i.test(c.replace(/\s/g, "")),
  );
  const idsOf = (row: Record<string, Json>) =>
    idColumns.map((c) => row[c]).filter((v): v is string => typeof v === "string" && v !== "");
  return (
    <div className="value-table">
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, MAX_ROWS).map((row, i) => (
            <tr
              key={i}
              className={idColumns.length ? "clickable" : undefined}
              onClick={idColumns.length ? () => focusGlobalIds(idsOf(row)) : undefined}
            >
              {columns.map((c) => (
                <td key={c}>{cell(row[c])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {(rows.length > MAX_ROWS || more) && (
        <p className="muted">{more ?? `… ${rows.length - MAX_ROWS}`}</p>
      )}
    </div>
  );
}

function cell(value: Json): string {
  if (value === null || value === undefined) return "";
  if (isKind(value, "element")) {
    const e = value as Record<string, Json>;
    return String(e.name ?? e.ifc_class);
  }
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}
