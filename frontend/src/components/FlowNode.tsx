// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// How one node looks on the canvas:
//
//   ╭──────────────────────────╮  header: icon in the colour of its group,
//   │ [■] Select Elements    ● │  name, status dot (green ok, orange skipped
//   ├──────────────────────────┤  because an input is missing, red error)
//   ● model                    │  inputs on the left (dot colour = data type)
//   ● query [IfcWall_______]   │  unconnected inputs show a widget
//   │           elements  12  ●│  outputs on the right with the item count;
//   ╰──────────────────────────╯  hover a dot to preview the value
//
// CSS classes "nodrag" / "nowheel" tell React Flow not to drag the node or
// zoom the canvas while the user types or scrolls inside a widget.
import { Handle, NodeToolbar, Position, type NodeProps } from "@xyflow/react";
import { Download, Eye, FolderOpen, Plus, X, Zap } from "lucide-react";
import { cssColor } from "../colors";
import { memo, useRef, useState } from "react";
import type { FlowNode } from "../api";
import type { NodeResultJson, PortSpec } from "../types";
import { nodeDescription, nodeLabel, optionLabel, portLabel } from "../i18n/nodes";
import type { Language } from "../i18n";
import { IconTile, nodeIcon } from "../icons";
import { groupOf } from "../library";
import { looksLikeTable, parseTsv, rowsFromMatrix } from "../tsv";
import { useEditor } from "./EditorContext";
import NextSteps from "./NextSteps";
import ValueView from "./ValueView";
import { classWord } from "../words";

function FlowNodeView({ id, data, selected }: NodeProps<FlowNode>) {
  const {
    setValue,
    connectedInputs,
    results,
    lang,
    mode,
    downloadFile,
    viewNode,
    toggleViewNode,
    nextSteps,
    addNext,
    beforeSteps,
    addBefore,
    searchNext,
    singleSelection,
  } = useEditor();
  // Nodes with a model, elements or shapes can be shown in 3D at their stage.
  const canShow3d = data.spec.outputs.some((p) =>
    ["ifc_file", "element", "geometry"].includes(p.type),
  );
  const shown3d = viewNode === id;
  const [showAll, setShowAll] = useState(false);
  const { spec, values, enabled } = data;
  const result = results[id];
  const connected = connectedInputs.get(id) ?? new Set<string>();
  const status = enabled ? (result?.status ?? "idle") : "disabled";
  const isPanel = spec.type_id === "params.panel";
  const group = groupOf(spec);

  return (
    <div
      className={`flow-node status-${status} ${selected ? "selected" : ""}`}
      style={{ "--group-color": group.color } as React.CSSProperties}
    >
      <div className="flow-node-header" title={nodeDescription(spec, lang)}>
        <IconTile icon={nodeIcon(spec, group.id)} color={group.color} size={22} />
        <span className="flow-node-title">{nodeLabel(spec, lang)}</span>
        {result?.cached && (
          <Zap className="cached" size={12} aria-label="from cache">
            <title>from cache</title>
          </Zap>
        )}
        {canShow3d && (
          <button
            className={`eye-button nodrag ${shown3d ? "on" : ""}`}
            title={
              lang === "de"
                ? "3D: diesen Arbeitsstand zeigen"
                : lang === "fr"
                  ? "3D : montrer cette étape"
                  : "3D: show this stage of the work"
            }
            aria-pressed={shown3d}
            onClick={() => toggleViewNode(id)}
          >
            <Eye size={13} />
          </button>
        )}
        <span className="status-dot" title={status} />
      </div>

      <div className="flow-node-body">
        {visibleInputs(spec.inputs, mode, showAll, values, connected).map((port) => (
          <div className="port-row" key={port.name}>
            <Handle
              type="target"
              position={Position.Left}
              id={port.name}
              style={{ background: port.color }}
              title={`${port.name}: ${port.type}${port.access === "list" ? " (list)" : ""}\n${port.description}`}
            />
            <span className="port-label">{portLabel(port.name, lang)}</span>
            {!connected.has(port.name) && (
              <InputWidget
                port={port}
                lang={lang}
                value={values[port.name]}
                nodeValues={values}
                onChange={(v) => setValue(id, port.name, v)}
              />
            )}
          </div>
        ))}

        {hiddenCount(spec.inputs, mode, showAll, values, connected) > 0 && (
          <button className="more-inputs nodrag" onClick={() => setShowAll(true)}>
            + {hiddenCount(spec.inputs, mode, showAll, values, connected)}{" "}
            {lang === "de" ? "Optionen" : "options"}
          </button>
        )}

        {spec.outputs.map((port) => (
          <div className="port-row output" key={port.name}>
            <span className="port-label">
              {portLabel(port.name, lang)}
              <ItemCount value={result?.outputs[port.name]} />
            </span>
            <Handle
              type="source"
              position={Position.Right}
              id={port.name}
              style={{ background: port.color }}
              title={preview(result?.outputs[port.name])}
            />
          </div>
        ))}

        {writtenFiles(spec, result).map((name) => (
          <button
            key={name}
            className="download-button nodrag"
            title={name}
            onClick={() => downloadFile(name)}
          >
            <Download size={13} /> {name}
          </button>
        ))}

        {isPanel && result?.status === "ok" && (
          <div className="panel nowheel nodrag">
            <ValueView value={result.outputs.data} />
          </div>
        )}
      </div>

      {result?.error && <Problem nodeId={id} result={result} />}

      {/* "What comes before?" left of the one selected node: what fills its open inputs */}
      <NodeToolbar
        isVisible={Boolean(selected && singleSelection)}
        position={Position.Left}
        align="start"
      >
        {selected && singleSelection && (
          <NextSteps
            kind="before"
            steps={beforeSteps(id, true)}
            lang={lang}
            onPick={(step) => addBefore(id, step)}
            onMore={null}
            collapsed={mode === "pro"}
          />
        )}
      </NodeToolbar>

      {/* "What next?" under the one selected node: the building blocks that fit */}
      <NodeToolbar
        isVisible={Boolean(selected && singleSelection)}
        position={Position.Bottom}
        align="start"
      >
        {selected && singleSelection && (
          <NextSteps
            steps={nextSteps(id)}
            lang={lang}
            onPick={(step) => addNext(id, step)}
            onMore={spec.outputs.length && searchNext ? () => searchNext(id) : null}
            collapsed={mode === "pro"}
          />
        )}
      </NodeToolbar>
    </div>
  );
}

const PROBLEM_TEXTS = {
  en: {
    empty: "Input «{port}» is empty.",
    waits: "Waits for «{node}».",
    show: "Show",
    file: "Choose file",
  },
  de: {
    empty: "Eingang «{port}» ist leer.",
    waits: "Wartet auf «{node}».",
    show: "Zeigen",
    file: "Datei wählen",
  },
  fr: {
    empty: "L'entrée «{port}» est vide.",
    waits: "Attend «{node}».",
    show: "Montrer",
    file: "Choisir un fichier",
  },
};

/**
 * Why a node did not run, in plain words, with a button that fixes it:
 *   Input «model» is empty.  [+ Load IFC]      (adds the node and connects it)
 *   Waits for «Select Elements».  [Show]       (jumps to the node to fix first)
 */
export function Problem({ nodeId, result }: { nodeId: string; result: NodeResultJson }) {
  const { lang, addSource, focusNode, typeLabel, nodeName, pickFile, setValue } = useEditor();
  const dialog = useRef<HTMLInputElement>(null);
  const texts = PROBLEM_TEXTS[lang];
  const hint = result.hint;
  if (hint?.kind === "missing_input" && hint.widget === "file") {
    // An empty file input: open the file dialog right here.
    return (
      <div className="flow-node-problem">
        <span>{texts.empty.replace("{port}", portLabel(hint.port, lang))}</span>
        <button className="fix-button nodrag" onClick={() => dialog.current?.click()}>
          <FolderOpen size={12} /> {texts.file}
        </button>
        <input
          ref={dialog}
          type="file"
          hidden
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) setValue(nodeId, hint.port, await pickFile(file));
          }}
        />
      </div>
    );
  }
  if (hint?.kind === "missing_input") {
    return (
      <div className="flow-node-problem">
        <span>{texts.empty.replace("{port}", portLabel(hint.port, lang))}</span>
        {hint.suggest && (
          <button
            className="fix-button nodrag"
            onClick={() => addSource(nodeId, hint.port, hint.suggest!)}
          >
            + {typeLabel(hint.suggest)}
          </button>
        )}
      </div>
    );
  }
  if (hint?.kind === "upstream") {
    return (
      <div className="flow-node-problem">
        <span>{texts.waits.replace("{node}", nodeName(hint.node))}</span>
        <button className="fix-button nodrag" onClick={() => focusNode(hint.node)}>
          {texts.show}
        </button>
      </div>
    );
  }
  return (
    <div className="flow-node-error" title={result.error ?? ""}>
      {result.error}
    </div>
  );
}

/** Files a writer node (Save IFC, Write Table, ...) has written in its last run. */
export function writtenFiles(
  spec: FlowNode["data"]["spec"],
  result: NodeResultJson | undefined,
): string[] {
  if (result?.status !== "ok" || !spec.inputs.some((p) => p.widget === "output_file")) return [];
  const path = result.outputs.path;
  const names = Array.isArray(path) ? path : [path];
  return [...new Set(names.filter((n): n is string => typeof n === "string" && n !== ""))];
}

/**
 * Simple mode keeps nodes small: optional inputs that are not connected and
 * still have their default are folded away behind "+ N options".
 */
export function visibleInputs(
  inputs: PortSpec[],
  mode: string,
  showAll: boolean,
  values: Record<string, unknown>,
  connected: Set<string>,
): PortSpec[] {
  if (mode === "pro" || showAll) return inputs;
  return inputs.filter((p) => !p.optional || connected.has(p.name) || values[p.name] != null);
}

export function hiddenCount(...args: Parameters<typeof visibleInputs>): number {
  return args[0].length - visibleInputs(...args).length;
}

/** How many items a list output holds (long lists arrive shortened, see serialize.py). */
export function itemCount(value: unknown): number | null {
  if (!Array.isArray(value)) return null;
  // The last entry of a shortened list is "… N more".
  const last = value[value.length - 1];
  const more = typeof last === "string" ? /^… (\d+) more$/.exec(last) : null;
  return more ? value.length - 1 + Number(more[1]) : value.length;
}

/** "(12)" after an output that holds a list, like the item count in Grasshopper. */
function ItemCount({ value }: { value: unknown }) {
  const count = itemCount(value);
  if (count === null) return null;
  return <span className="item-count">{count}</span>;
}

/** The input field shown for an unconnected input. */
export function InputWidget({
  port,
  lang,
  value,
  nodeValues,
  onChange,
}: {
  port: PortSpec;
  lang: Language;
  value: unknown;
  nodeValues: Record<string, unknown>;
  onChange: (value: unknown) => void;
}) {
  const current = value ?? port.default;

  // IFC files, elements and shapes can only come from a wire.
  if (port.type === "ifc_file" || port.type === "element" || port.type === "geometry") return null;

  if (port.options && port.widget === "suggest") {
    // free text with suggestions, e.g. the query of Select Elements ("IfcWall – Wände")
    const list = `suggest-${port.name}`;
    return (
      <>
        <input
          className="nodrag"
          type="text"
          list={list}
          value={String(current ?? "")}
          onChange={(e) => onChange(e.target.value || null)}
        />
        <datalist id={list}>
          {port.options.map((o) => (
            <option key={o} value={o}>
              {classWord(o, lang) ?? optionLabel(o, lang)}
            </option>
          ))}
        </datalist>
      </>
    );
  }
  if (port.options) {
    return (
      <select
        className="nodrag"
        value={String(current ?? "")}
        onChange={(e) => onChange(e.target.value || null)}
      >
        {port.optional && <option value="">—</option>}
        {port.options.map((o) => (
          <option key={o} value={o}>
            {optionLabel(o, lang)}
          </option>
        ))}
      </select>
    );
  }
  if (port.type === "boolean" || port.widget === "toggle") {
    return (
      <input
        className="nodrag"
        type="checkbox"
        checked={Boolean(current)}
        onChange={(e) => onChange(e.target.checked)}
      />
    );
  }
  if (port.widget === "slider") {
    // The slider range comes from the node's "minimum"/"maximum" inputs.
    const min = Number(nodeValues.minimum ?? 0);
    const max = Number(nodeValues.maximum ?? 10);
    return (
      <span className="slider nodrag">
        <input
          type="range"
          min={min}
          max={max}
          step={(max - min) / 100 || 0.1}
          value={Number(current ?? 0)}
          onChange={(e) => onChange(Number(e.target.value))}
        />
        <span>{Number(current ?? 0)}</span>
      </span>
    );
  }
  if (port.widget === "code") {
    return (
      <textarea
        className="code nodrag nowheel"
        rows={5}
        value={String(current ?? "")}
        onChange={(e) => onChange(e.target.value)}
        spellCheck={false}
      />
    );
  }
  if (port.widget === "table") {
    return <TableWidget value={current} onChange={onChange} />;
  }
  if (port.widget === "mapping") {
    return <MappingWidget value={current} onChange={onChange} />;
  }
  if (port.widget === "file") {
    // 📂 opens the file dialog; the file goes into the workspace and its name
    // is filled in. Typing a name also works (suggestions: see <datalist> in App.tsx).
    return <FilePicker port={port} value={current} onChange={onChange} />;
  }
  if (port.widget === "output_file") {
    // Name of the file this node writes (it appears in the files panel).
    return (
      <input
        className="nodrag"
        type="text"
        placeholder="export.xlsx"
        value={String(current ?? "")}
        onChange={(e) => onChange(e.target.value || null)}
      />
    );
  }
  if (port.type === "vector") {
    // Typed as text "x, y, z" (Python reads it with as_vector, see vector.py).
    return (
      <input
        className="nodrag"
        type="text"
        placeholder="x, y, z"
        value={typeof current === "string" ? current : vectorText(current)}
        onChange={(e) => onChange(e.target.value || null)}
      />
    );
  }
  if (port.type === "number") {
    return (
      <input
        className="nodrag"
        type="number"
        value={current === null || current === undefined ? "" : Number(current)}
        onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}
      />
    );
  }
  // Text, dict and "any": plain text. JSON like [1,2] or {"a":1} is parsed.
  return (
    <input
      className="nodrag"
      type="text"
      placeholder={port.optional ? "optional" : ""}
      value={typeof current === "string" ? current : current == null ? "" : JSON.stringify(current)}
      onChange={(e) => onChange(parseText(e.target.value, port.type))}
    />
  );
}

/**
 * Preview of a pasted table. Click it and press Ctrl+V to replace the data
 * with cells copied from Excel.
 */
function TableWidget({ value, onChange }: { value: unknown; onChange: (v: unknown) => void }) {
  const { lang } = useEditor();
  const rows = (Array.isArray(value) ? value : []) as Record<string, unknown>[];
  const columns = [...new Set(rows.flatMap((r) => Object.keys(r)))];
  const hint =
    lang === "de"
      ? "Hier klicken, dann Ctrl+V: Zellen aus Excel einfügen"
      : lang === "fr"
        ? "Cliquer ici puis Ctrl+V : coller des cellules Excel"
        : "Click here, then Ctrl+V: paste cells from Excel";
  return (
    <div
      className="table-widget nodrag nowheel"
      tabIndex={0}
      title={hint}
      onPaste={(e) => {
        const text = e.clipboardData.getData("text/plain");
        if (!looksLikeTable(text)) return;
        e.preventDefault();
        e.stopPropagation(); // don't also create a new table node
        onChange(rowsFromMatrix(parseTsv(text)));
      }}
    >
      {rows.length === 0 ? (
        <span className="table-empty">{hint}</span>
      ) : (
        <>
          <table>
            <thead>
              <tr>
                {columns.slice(0, 5).map((c) => (
                  <th key={c}>{c}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, 6).map((row, i) => (
                <tr key={i}>
                  {columns.slice(0, 5).map((c) => (
                    <td key={c}>{String(row[c] ?? "")}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <small>
            {rows.length} × {columns.length}
          </small>
        </>
      )}
    </div>
  );
}

const MAPPING_TEXTS = {
  en: { if: "If", then: "Then", add: "Row", hint: "* = everything else, > 100, EI*" },
  de: { if: "Wenn", then: "Dann", add: "Zeile", hint: "* = alles andere, > 100, EI*" },
  fr: { if: "Si", then: "Alors", add: "Ligne", hint: "* = tout le reste, > 100, EI*" },
};

/**
 * "If -> then" table of Map Values (like IFS in Excel). Rows can be typed,
 * added and removed, or pasted from Excel (two columns). Colour names in
 * "then" get a swatch, so a colour table can be read at a glance.
 */
function MappingWidget({ value, onChange }: { value: unknown; onChange: (v: unknown) => void }) {
  const { lang } = useEditor();
  const texts = MAPPING_TEXTS[lang];
  const rows = (Array.isArray(value) ? value : []).map((row) => {
    const cells = row && typeof row === "object" ? Object.values(row as object) : [];
    return { if: String(cells[0] ?? ""), then: String(cells[1] ?? "") };
  });
  const update = (next: { if: string; then: string }[]) => onChange(next);
  return (
    <div
      className="mapping-widget nodrag nowheel"
      onPaste={(e) => {
        const text = e.clipboardData.getData("text/plain");
        if (!looksLikeTable(text)) return;
        e.preventDefault();
        e.stopPropagation(); // don't also create a table node
        const pasted = parseTsv(text)
          .filter((cells) => cells.length >= 2)
          .map((cells) => ({ if: cells[0], then: cells[1] }));
        if (pasted.length) update(pasted);
      }}
    >
      <div className="mapping-row mapping-head">
        <span>{texts.if}</span>
        <span>{texts.then}</span>
      </div>
      {rows.map((row, index) => {
        const color = cssColor(row.then);
        return (
          <div className="mapping-row" key={index}>
            <input
              type="text"
              value={row.if}
              placeholder="*"
              onChange={(e) =>
                update(rows.map((r, i) => (i === index ? { ...r, if: e.target.value } : r)))
              }
            />
            <span className="mapping-then">
              {color && <span className="swatch" style={{ background: color }} />}
              <input
                type="text"
                value={row.then}
                onChange={(e) =>
                  update(rows.map((r, i) => (i === index ? { ...r, then: e.target.value } : r)))
                }
              />
            </span>
            <button
              className="icon-button"
              aria-label="Remove"
              onClick={() => update(rows.filter((_, i) => i !== index))}
            >
              <X size={11} />
            </button>
          </div>
        );
      })}
      <div className="mapping-foot">
        <button className="more-inputs" onClick={() => update([...rows, { if: "", then: "" }])}>
          <Plus size={11} /> {texts.add}
        </button>
        <small>{texts.hint}</small>
      </div>
    </div>
  );
}

function FilePicker({
  port,
  value,
  onChange,
}: {
  port: PortSpec;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  const { pickFile } = useEditor();
  const dialog = useRef<HTMLInputElement>(null);
  return (
    <span className="file-picker nodrag">
      <button
        type="button"
        className="icon-button"
        title="Choose file"
        aria-label="Choose file"
        onClick={() => dialog.current?.click()}
      >
        <FolderOpen size={14} />
      </button>
      <input
        type="text"
        list="ifcwizard-files"
        placeholder={port.accept ?? "file"}
        value={String(value ?? "")}
        onChange={(e) => onChange(e.target.value || null)}
      />
      <input
        ref={dialog}
        type="file"
        hidden
        accept={port.accept ?? undefined}
        onChange={async (e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) onChange(await pickFile(file));
        }}
      />
    </span>
  );
}

function vectorText(value: unknown): string {
  if (Array.isArray(value)) return value.join(", ");
  if (value && typeof value === "object" && "x" in value) {
    const v = value as { x: number; y: number; z: number };
    return `${v.x}, ${v.y}, ${v.z}`;
  }
  return "";
}

function parseText(text: string, type: string): unknown {
  if (text === "") return null;
  if (type === "string") return text;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

/** Short text version of an output value for tooltips and panels. */
function preview(value: unknown, maxLength = 300): string {
  if (value === undefined) return "";
  const text = typeof value === "string" ? value : JSON.stringify(value, null, 2);
  return text.length > maxLength ? `${text.slice(0, maxLength)}…` : text;
}

export default memo(FlowNodeView);
