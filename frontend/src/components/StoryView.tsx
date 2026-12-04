// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The story view: the graph as a list of steps that read as sentences, with
// their result right below, and "what next?" under the current step. Same
// graph as the node view (switch in the pane header); see docs/GUIDED_BUILDING.md.
//
//   ① Open the model  [📂 sample_building.ifc]                 ✓ IFC4 model
//   │
//   ② Find IfcWall    query [IfcWall_______]                   ✓ 12 elements
//   │   What next?  [Filter] [Elements to Table] [Colour by] … [More]
import type { Edge } from "@xyflow/react";
import { BookOpen, Eye, FileSpreadsheet, FilePlus2, FolderOpen, Trash2, Wand2 } from "lucide-react";
import { useMemo, useState } from "react";
import type { FlowNode } from "../api";
import { sentence } from "../guide";
import type { Language } from "../i18n";
import { nodeLabel, portLabel } from "../i18n/nodes";
import { IconTile, nodeIcon } from "../icons";
import { groupOf } from "../library";
import type { NodeResultJson, NodeSpec } from "../types";
import { useEditor } from "./EditorContext";
import { InputWidget, itemCount, Problem, visibleInputs, writtenFiles } from "./FlowNode";
import NextSteps from "./NextSteps";

const TEXTS = {
  en: {
    empty: "How do you want to start?",
    open: "Open a model",
    openText: "An IFC file from your computer",
    table: "Read a table",
    tableText: "Excel or CSV, e.g. properties to write",
    blank: "Start a new model",
    blankText: "Build from scratch",
    learn: "Learn by example",
    learnText: "Missions on a sample building",
    wizard: "Let the wizard do it",
    wizardText: "Describe your task",
    from: "from step",
    items: "elements",
    rows: "rows",
    model: "model",
    show3d: "Show this stage in 3D",
    remove: "Remove this step",
    off: "switched off",
  },
  de: {
    empty: "Womit möchtest du beginnen?",
    open: "Ein Modell öffnen",
    openText: "Eine IFC-Datei von deinem Computer",
    table: "Eine Tabelle lesen",
    tableText: "Excel oder CSV, z. B. Eigenschaften zum Schreiben",
    blank: "Neues Modell beginnen",
    blankText: "Von Grund auf bauen",
    learn: "Am Beispiel lernen",
    learnText: "Missionen an einem Beispielgebäude",
    wizard: "Den Assistenten machen lassen",
    wizardText: "Beschreibe deine Aufgabe",
    from: "aus Schritt",
    items: "Elemente",
    rows: "Zeilen",
    model: "Modell",
    show3d: "Diesen Arbeitsstand in 3D zeigen",
    remove: "Diesen Schritt entfernen",
    off: "ausgeschaltet",
  },
  fr: {
    empty: "Par quoi veux-tu commencer ?",
    open: "Ouvrir un modèle",
    openText: "Un fichier IFC de ton ordinateur",
    table: "Lire un tableau",
    tableText: "Excel ou CSV, p. ex. des propriétés à écrire",
    blank: "Commencer un nouveau modèle",
    blankText: "Construire de zéro",
    learn: "Apprendre par l'exemple",
    learnText: "Des missions sur un bâtiment exemple",
    wizard: "Laisser faire l'assistant",
    wizardText: "Décris ta tâche",
    from: "de l'étape",
    items: "éléments",
    rows: "lignes",
    model: "modèle",
    show3d: "Montrer cette étape en 3D",
    remove: "Supprimer cette étape",
    off: "désactivée",
  },
};
type Texts = (typeof TEXTS)["en"];

interface Props {
  nodes: FlowNode[];
  edges: Edge[];
  /** Select a step (the info panel and the 3D view follow). */
  onSelect: (nodeId: string) => void;
  onRemove: (nodeId: string) => void;
  /** Add the first step (an empty story). */
  onStart: (typeId: string) => void;
  onLearn: () => void;
  onWizard: () => void;
  /** Shown above the steps, e.g. the running mission. */
  banner?: React.ReactNode;
}

export default function StoryView(props: Props) {
  const { nodes, edges } = props;
  const editor = useEditor();
  const { lang, results, connectedInputs, nextSteps, addNext, searchNext, viewNode } = editor;
  const { beforeSteps, addBefore } = editor;
  const t = TEXTS[lang];
  const steps = useMemo(() => storyOrder(nodes, edges), [nodes, edges]);
  const number = new Map(steps.map((n, i) => [n.id, i + 1]));
  const [active, setActive] = useState<string | null>(null);
  // the step "what next?" is about: the chosen one, else the selected, else the last
  const current =
    steps.find((n) => n.id === active)?.id ??
    steps.find((n) => n.selected)?.id ??
    steps[steps.length - 1]?.id;

  if (!steps.length) return <StoryStart t={t} {...props} />;

  return (
    <div className="story nowheel">
      {props.banner && <div className="story-banner">{props.banner}</div>}
      <ol className="story-steps">
        {steps.map((node) => {
          const { spec, values, enabled } = node.data;
          const result = results[node.id];
          const connected = connectedInputs.get(node.id) ?? new Set<string>();
          const group = groupOf(spec);
          const status = enabled ? (result?.status ?? "idle") : "disabled";
          const sources = edges
            .filter((e) => e.target === node.id)
            .map((e) => number.get(e.source))
            .filter((n): n is number => n !== undefined);
          return (
            <li
              key={node.id}
              className={`story-step status-${status} ${node.id === current ? "current" : ""}`}
              style={{ "--group-color": group.color } as React.CSSProperties}
              onClick={() => {
                setActive(node.id);
                props.onSelect(node.id);
              }}
            >
              <span className="story-number">{number.get(node.id)}</span>
              <div className="story-card">
                <div className="story-head">
                  <IconTile icon={nodeIcon(spec, group.id)} color={group.color} size={26} />
                  <span className="story-sentence">
                    {sentence(spec, values, connected, lang, nodeLabel(spec, lang))}
                  </span>
                  <span className="story-result">{outcome(spec, result, enabled, t)}</span>
                  <button
                    className={`icon-button small ${viewNode === node.id ? "on" : ""}`}
                    title={t.show3d}
                    onClick={(e) => {
                      e.stopPropagation();
                      editor.toggleViewNode(node.id);
                    }}
                  >
                    <Eye size={14} />
                  </button>
                  <button
                    className="icon-button small"
                    title={t.remove}
                    onClick={(e) => {
                      e.stopPropagation();
                      props.onRemove(node.id);
                    }}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
                <StepInputs node={node} connected={connected} lang={lang} />
                {sources.length > 0 && (
                  <div className="story-from">
                    ↳ {t.from} {[...new Set(sources)].sort((a, b) => a - b).join(", ")}
                  </div>
                )}
                {writtenFiles(spec, result).map((name) => (
                  <button
                    key={name}
                    className="download-button"
                    onClick={(e) => {
                      e.stopPropagation();
                      editor.downloadFile(name);
                    }}
                  >
                    {name}
                  </button>
                ))}
                {result?.error && <Problem nodeId={node.id} result={result} />}
              </div>
              {node.id === current && (
                <div className="story-next" onClick={(e) => e.stopPropagation()}>
                  <NextSteps
                    look="cards"
                    kind="before"
                    steps={beforeSteps(node.id, false)}
                    lang={lang}
                    onPick={(step) => addBefore(node.id, step)}
                    onMore={null}
                  />
                  <NextSteps
                    look="cards"
                    steps={nextSteps(node.id)}
                    lang={lang}
                    onPick={(step) => {
                      addNext(node.id, step);
                      setActive(null); // the new step becomes the current one
                    }}
                    onMore={spec.outputs.length && searchNext ? () => searchNext(node.id) : null}
                  />
                </div>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

/** The inputs a step still needs typed in (wired ones come from earlier steps). */
function StepInputs({
  node,
  connected,
  lang,
}: {
  node: FlowNode;
  connected: Set<string>;
  lang: Language;
}) {
  const { setValue, mode } = useEditor();
  const { spec, values } = node.data;
  const ports = visibleInputs(spec.inputs, mode, false, values, connected).filter(
    (p) => !connected.has(p.name),
  );
  if (!ports.length) return null;
  return (
    <div className="story-inputs nodrag" onClick={(e) => e.stopPropagation()}>
      {ports.map((port) => (
        <label key={port.name} className="story-input">
          <span>{portLabel(port.name, lang)}</span>
          <InputWidget
            port={port}
            lang={lang}
            value={values[port.name]}
            nodeValues={values}
            onChange={(v) => setValue(node.id, port.name, v)}
          />
        </label>
      ))}
    </div>
  );
}

/** "✓ 12 elements", "✓ IFC4 model", "✓ 3.5" or nothing while not run. */
function outcome(
  spec: NodeSpec,
  result: NodeResultJson | undefined,
  enabled: boolean,
  t: Texts,
): string {
  if (!enabled) return t.off;
  if (result?.status !== "ok") return "";
  const first = spec.outputs[0];
  const value = first ? result.outputs[first.name] : undefined;
  const count = itemCount(value);
  if (count !== null) {
    const rows =
      Array.isArray(value) && value.some((v) => v && typeof v === "object" && !("kind" in v));
    return `✓ ${count.toLocaleString()} ${rows ? t.rows : t.items}`;
  }
  if (value && typeof value === "object" && "kind" in value && value.kind === "ifc_file")
    return `✓ ${(value as { schema?: string }).schema ?? "IFC"} ${t.model}`;
  if (typeof value === "number" || typeof value === "boolean") return `✓ ${String(value)}`;
  if (typeof value === "string" && value)
    return `✓ ${value.length > 24 ? `${value.slice(0, 24)}…` : value}`;
  return "✓";
}

/**
 * Steps in the order they run: a node after all nodes it gets data from;
 * among those ready, top to bottom and left to right on the canvas.
 */
export function storyOrder(nodes: FlowNode[], edges: Edge[]): FlowNode[] {
  const waiting = new Map(nodes.map((n) => [n.id, 0]));
  for (const e of edges)
    if (waiting.has(e.target) && waiting.has(e.source))
      waiting.set(e.target, (waiting.get(e.target) ?? 0) + 1);
  const byPlace = (a: FlowNode, b: FlowNode) =>
    a.position.x - b.position.x || a.position.y - b.position.y;
  const ready = nodes.filter((n) => waiting.get(n.id) === 0).sort(byPlace);
  const order: FlowNode[] = [];
  while (ready.length) {
    const node = ready.shift()!;
    order.push(node);
    for (const e of edges.filter((e) => e.source === node.id)) {
      const left = (waiting.get(e.target) ?? 0) - 1;
      waiting.set(e.target, left);
      if (left === 0) {
        const next = nodes.find((n) => n.id === e.target);
        if (next) ready.push(next);
        ready.sort(byPlace);
      }
    }
  }
  // a cycle can't run; show the rest anyway, in canvas order
  return [...order, ...nodes.filter((n) => !order.includes(n)).sort(byPlace)];
}

function StoryStart({ t, onStart, onLearn, onWizard }: Props & { t: Texts }) {
  const cards: [string, string, React.ReactNode, () => void][] = [
    [t.open, t.openText, <FolderOpen key="i" size={22} />, () => onStart("ifc.load")],
    [t.table, t.tableText, <FileSpreadsheet key="i" size={22} />, () => onStart("data.read_table")],
    [t.blank, t.blankText, <FilePlus2 key="i" size={22} />, () => onStart("ifc.new")],
    [t.learn, t.learnText, <BookOpen key="i" size={22} />, onLearn],
    [t.wizard, t.wizardText, <Wand2 key="i" size={22} />, onWizard],
  ];
  return (
    <div className="story story-empty">
      <h2>{t.empty}</h2>
      <div className="story-start">
        {cards.map(([title, text, icon, action]) => (
          <button key={title} className="story-start-card" onClick={action}>
            <span className="story-start-icon">{icon}</span>
            <strong>{title}</strong>
            <span>{text}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
