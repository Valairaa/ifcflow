// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The wizard: "What do you want to do?" in plain language. Step 1: describe
// the task or pick a card (recipes.ts ranks the cards by the words typed,
// offline). Step 2: a few questions (which model, which scheme, ...). Then the
// wizard builds the nodes on the canvas, framed and titled, and they run.
//
//   ┌ Was möchtest du tun? ─────────────────────────────── ✕ ┐
//   │ [ z.B. «Geschosse einheitlich benennen»            ]   │
//   │ [■ Base Quantities] [■ Geschosse] [■ Schichten] …      │
//   └────────────────────────────────────────────────────────┘
import {
  ArrowDownWideNarrow,
  ArrowLeft,
  BoxSelect,
  Bot,
  Calculator,
  Layers2,
  LoaderCircle,
  Palette,
  Plus,
  Replace,
  Sparkles,
  TableCellsMerge,
  Tags,
  Trash2,
  Upload,
  Wand2,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { WorkspaceFile } from "../engine";
import type { Language } from "../i18n";
import { optionLabel } from "../i18n/nodes";
import { IconTile } from "../icons";
import { defaultAnswers, rankRecipes, type Answers, type Question, type Recipe } from "../recipes";
import { parseTsv, rowsFromMatrix } from "../tsv";
import type { GraphJson, NodeSpec } from "../types";
import { AiError, generateGraph, rememberKey, savedKey } from "../ai";

/** Value of the model question that stands for the bundled sample building. */
export const SAMPLE_BUILDING = "__sample_building__";

const ICONS: Record<string, LucideIcon> = {
  Calculator,
  Tags,
  ArrowDownWideNarrow,
  Replace,
  TableCellsMerge,
  Layers2,
  BoxSelect,
  Palette,
};

const TEXTS = {
  de: {
    title: "Was möchtest du tun?",
    placeholder: "Beschreibe es in eigenen Worten, z.B. «Geschosse einheitlich benennen»",
    noMatch: "Dazu kenne ich keine fertige Aufgabe. Wähle eine ähnliche oder baue es mit Nodes.",
    back: "Zurück",
    create: "Nodes erstellen",
    sample: "Beispielgebäude (zum Ausprobieren)",
    upload: "IFC hochladen …",
    addRow: "Zeile",
    pasteHint: "Tipp: Zellen aus Excel in die erste Zelle einfügen.",
    explain:
      "Der Assistent baut die passenden Nodes auf und rechnet sofort. Du siehst jeden Schritt und kannst alles anpassen. Das Modell bleibt in deinem Browser.",
    yes: "Ja",
    aiTitle: "Nichts Passendes? Mit KI bauen",
    aiText:
      "Claude (Anthropic) baut die Nodes aus deinem Satz. Gesendet werden nur dein Satz und die Liste der Werkzeuge – nie dein Modell oder Dateinamen. Es braucht deinen eigenen API-Schlüssel, die Kosten laufen darüber.",
    aiKey: "Anthropic API-Schlüssel",
    aiGetKey: "Schlüssel erstellen",
    aiRemember: "In diesem Browser merken",
    aiBuild: "Mit KI bauen",
    aiBusy: "Claude baut die Nodes …",
    aiDropped: "Weggelassen, weil es diese Werkzeuge nicht gibt:",
    aiNeedText: "Beschreibe oben zuerst, was du tun möchtest.",
  },
  en: {
    title: "What do you want to do?",
    placeholder: "Describe it in your own words, e.g. “name the storeys consistently”",
    noMatch: "I don't know a ready-made task for that. Pick a similar one or build it with nodes.",
    back: "Back",
    create: "Create nodes",
    sample: "Sample building (to try it out)",
    upload: "Upload IFC …",
    addRow: "Row",
    pasteHint: "Tip: paste cells from Excel into the first cell.",
    explain:
      "The wizard builds the matching nodes and runs them right away. You see every step and can change everything. The model stays in your browser.",
    yes: "Yes",
    aiTitle: "Nothing fits? Build it with AI",
    aiText:
      "Claude (Anthropic) builds the nodes from your sentence. Only your sentence and the list of tools are sent – never your model or file names. It needs your own API key, which pays for it.",
    aiKey: "Anthropic API key",
    aiGetKey: "Create a key",
    aiRemember: "Remember in this browser",
    aiBuild: "Build with AI",
    aiBusy: "Claude is building the nodes …",
    aiDropped: "Left out because these tools don't exist:",
    aiNeedText: "First describe above what you want to do.",
  },
  fr: {
    title: "Que voulez-vous faire ?",
    placeholder: "Décrivez-le avec vos mots, p.ex. « nommer les étages »",
    noMatch: "Pas de tâche prête pour cela. Choisissez-en une proche ou utilisez les nœuds.",
    back: "Retour",
    create: "Créer les nœuds",
    sample: "Bâtiment d'exemple (pour essayer)",
    upload: "Téléverser IFC …",
    addRow: "Ligne",
    pasteHint: "Astuce : coller des cellules Excel dans la première cellule.",
    explain:
      "L'assistant crée les nœuds et les calcule aussitôt. Chaque étape reste visible et modifiable. Le modèle reste dans votre navigateur.",
    yes: "Oui",
    aiTitle: "Rien ne convient ? Construire avec l'IA",
    aiText:
      "Claude (Anthropic) crée les nœuds à partir de votre phrase. Seuls la phrase et la liste des outils sont envoyés – jamais le modèle ni les noms de fichiers. Il faut votre propre clé API, qui paie l'usage.",
    aiKey: "Clé API Anthropic",
    aiGetKey: "Créer une clé",
    aiRemember: "Mémoriser dans ce navigateur",
    aiBuild: "Construire avec l'IA",
    aiBusy: "Claude crée les nœuds …",
    aiDropped: "Omis car ces outils n'existent pas :",
    aiNeedText: "Décrivez d'abord ce que vous voulez faire.",
  },
} satisfies Record<Language, Record<string, string>>;

interface Props {
  lang: Language;
  files: WorkspaceFile[];
  specs: NodeSpec[];
  onUpload: (files: FileList) => Promise<void> | void;
  onCreate: (recipe: Recipe, answers: Answers) => void;
  /** A graph built by the AI; "model" is the chosen IFC file (or SAMPLE_BUILDING). */
  onCreateGraph: (graph: GraphJson, model: string, title: string) => void;
  onClose: () => void;
}

export default function Wizard(props: Props) {
  const { lang, files, onUpload, onCreate, onClose } = props;
  const text = TEXTS[lang];
  const [query, setQuery] = useState("");
  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [answers, setAnswers] = useState<Answers>({});
  const inputRef = useRef<HTMLInputElement>(null);
  const matches = useMemo(() => rankRecipes(query), [query]);
  const models = files.filter((f) => /\.ifc$/i.test(f.name)).map((f) => f.name);

  useEffect(() => inputRef.current?.focus(), []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const choose = (picked: Recipe) => {
    setRecipe(picked);
    setAnswers({ ...defaultAnswers(picked), model: models[0] ?? SAMPLE_BUILDING });
  };
  const set = (id: string, value: unknown) => setAnswers((a) => ({ ...a, [id]: value }));

  return (
    <div className="wizard-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="wizard" role="dialog" aria-modal aria-label={text.title}>
        <header>
          {recipe ? (
            <button className="icon-button" aria-label={text.back} onClick={() => setRecipe(null)}>
              <ArrowLeft size={17} />
            </button>
          ) : (
            <IconTile icon={Wand2} color="#5e5ce6" size={28} />
          )}
          <h2>{recipe ? recipe.title[lang] : text.title}</h2>
          <button className="icon-button" aria-label="Close" onClick={onClose}>
            <X size={17} />
          </button>
        </header>

        {!recipe && (
          <>
            <label className="wizard-ask">
              <Sparkles size={16} />
              <input
                ref={inputRef}
                value={query}
                placeholder={text.placeholder}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && matches[0] && choose(matches[0])}
              />
            </label>
            {matches.length === 0 && <p className="wizard-note">{text.noMatch}</p>}
            <div className="wizard-cards">
              {matches.map((r) => (
                <button key={r.id} className="example-card" onClick={() => choose(r)}>
                  <IconTile icon={ICONS[r.icon] ?? Wand2} color={r.color} size={34} />
                  <strong>{r.title[lang]}</strong>
                  <small>{r.text[lang]}</small>
                </button>
              ))}
            </div>
            <p className="wizard-note">{text.explain}</p>
            <AiBuilder
              query={query}
              lang={lang}
              models={models}
              specs={props.specs}
              text={text}
              onUpload={onUpload}
              onCreateGraph={props.onCreateGraph}
            />
          </>
        )}

        {recipe && (
          <form
            className="wizard-form"
            onSubmit={(e) => {
              e.preventDefault();
              onCreate(recipe, answers);
            }}
          >
            <p className="wizard-note">{recipe.text[lang]}</p>
            {recipe.questions.map((q) => (
              <QuestionField
                key={q.id}
                question={q}
                lang={lang}
                value={answers[q.id]}
                models={models}
                text={text}
                onUpload={onUpload}
                onChange={(v) => set(q.id, v)}
              />
            ))}
            <footer>
              <button type="button" className="button" onClick={() => setRecipe(null)}>
                {text.back}
              </button>
              <button type="submit" className="button primary">
                <Wand2 size={15} /> {text.create}
              </button>
            </footer>
          </form>
        )}
      </div>
    </div>
  );
}

function QuestionField({
  question,
  lang,
  value,
  models,
  text,
  onUpload,
  onChange,
}: {
  question: Question;
  lang: Language;
  value: unknown;
  models: string[];
  text: (typeof TEXTS)[Language];
  onUpload: (files: FileList) => Promise<void> | void;
  onChange: (value: unknown) => void;
}) {
  const upload = useRef<HTMLInputElement>(null);
  const label = <span className="wizard-label">{question.label[lang]}</span>;
  const help = question.help && <small className="wizard-help">{question.help[lang]}</small>;

  switch (question.kind) {
    case "model":
      return (
        <div className="wizard-field">
          {label}
          <div className="wizard-row">
            <select value={String(value ?? "")} onChange={(e) => onChange(e.target.value)}>
              {models.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
              <option value={SAMPLE_BUILDING}>{text.sample}</option>
            </select>
            <button type="button" className="button" onClick={() => upload.current?.click()}>
              <Upload size={14} /> {text.upload}
            </button>
            <input
              ref={upload}
              type="file"
              accept=".ifc"
              hidden
              onChange={async (e) => {
                const chosen = e.target.files;
                if (chosen?.length) {
                  const name = chosen[0].name;
                  await onUpload(chosen);
                  onChange(name);
                }
                e.target.value = "";
              }}
            />
          </div>
        </div>
      );
    case "choice":
      return (
        <label className="wizard-field">
          {label}
          <select value={String(value ?? "")} onChange={(e) => onChange(e.target.value)}>
            {question.options?.map((o) => (
              <option key={o} value={o}>
                {optionLabel(o, lang)}
              </option>
            ))}
          </select>
          {help}
        </label>
      );
    case "number":
      return (
        <label className="wizard-field">
          {label}
          <div className="wizard-row">
            <input
              type="number"
              step="any"
              value={String(value ?? "")}
              onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}
            />
            {question.unit && <span className="muted">{question.unit}</span>}
          </div>
          {help}
        </label>
      );
    case "boolean":
      return (
        <label className="wizard-field wizard-check">
          <input
            type="checkbox"
            checked={Boolean(value)}
            onChange={(e) => onChange(e.target.checked)}
          />
          {label}
        </label>
      );
    case "table":
      return (
        <div className="wizard-field">
          {label}
          <TableField
            rows={(value as Record<string, unknown>[]) ?? []}
            text={text}
            onChange={onChange}
          />
          <small className="wizard-help">{text.pasteHint}</small>
        </div>
      );
    default:
      return (
        <label className="wizard-field">
          {label}
          <input value={String(value ?? "")} onChange={(e) => onChange(e.target.value)} />
          {help}
        </label>
      );
  }
}

/** A small editable table; Excel cells pasted into it replace its rows. */
function TableField({
  rows,
  text,
  onChange,
}: {
  rows: Record<string, unknown>[];
  text: (typeof TEXTS)[Language];
  onChange: (rows: Record<string, unknown>[]) => void;
}) {
  const columns = rows.length ? Object.keys(rows[0]) : ["Abfrage", "Code", "Bezeichnung"];
  const edit = (index: number, column: string, value: string) =>
    onChange(rows.map((row, i) => (i === index ? { ...row, [column]: value } : row)));
  return (
    <div className="wizard-table">
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c}>{c}</th>
            ))}
            <th />
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {columns.map((c) => (
                <td key={c}>
                  <input
                    value={String(row[c] ?? "")}
                    onChange={(e) => edit(index, c, e.target.value)}
                    onPaste={(e) => {
                      const pasted = e.clipboardData.getData("text/plain");
                      if (!pasted.includes("\t")) return;
                      e.preventDefault();
                      const matrix = parseTsv(pasted);
                      // With a header row matching our columns: use it, otherwise map by position.
                      const hasHeader = matrix[0]?.some((cell) => columns.includes(cell.trim()));
                      onChange(
                        hasHeader
                          ? rowsFromMatrix(matrix)
                          : matrix.map((cells) =>
                              Object.fromEntries(columns.map((col, i) => [col, cells[i] ?? ""])),
                            ),
                      );
                    }}
                  />
                </td>
              ))}
              <td>
                <button
                  type="button"
                  className="icon-button"
                  aria-label="Remove"
                  onClick={() => onChange(rows.filter((_, i) => i !== index))}
                >
                  <Trash2 size={14} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <button
        type="button"
        className="button"
        onClick={() => onChange([...rows, Object.fromEntries(columns.map((c) => [c, ""]))])}
      >
        <Plus size={14} /> {text.addRow}
      </button>
    </div>
  );
}

/** Free text -> graph with Claude, using the user's own API key. */
function AiBuilder({
  query,
  lang,
  models,
  specs,
  text,
  onUpload,
  onCreateGraph,
}: {
  query: string;
  lang: Language;
  models: string[];
  specs: NodeSpec[];
  text: (typeof TEXTS)[Language];
  onUpload: (files: FileList) => Promise<void> | void;
  onCreateGraph: Props["onCreateGraph"];
}) {
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState(savedKey);
  const [remember, setRemember] = useState(() => savedKey() !== "");
  const [model, setModel] = useState<unknown>(models[0] ?? SAMPLE_BUILDING);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  const build = async () => {
    if (!query.trim()) return setNote(text.aiNeedText);
    setBusy(true);
    setNote(null);
    rememberKey(remember ? key.trim() : null);
    try {
      const result = await generateGraph(key.trim(), query.trim(), specs);
      if (!result.graph) {
        setNote(result.explanation);
        return;
      }
      if (result.dropped.length) console.info(text.aiDropped, result.dropped);
      onCreateGraph(result.graph, String(model), result.title);
    } catch (error) {
      setNote(error instanceof AiError ? error.message : String(error));
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return (
      <button type="button" className="wizard-ai-toggle" onClick={() => setOpen(true)}>
        <Bot size={16} /> {text.aiTitle}
      </button>
    );
  }
  return (
    <form
      className="wizard-ai"
      onSubmit={(e) => {
        e.preventDefault();
        void build();
      }}
    >
      <strong>
        <Bot size={16} /> {text.aiTitle}
      </strong>
      <p className="wizard-note">{text.aiText}</p>
      <QuestionField
        question={{
          id: "model",
          kind: "model",
          label: { de: "Welches Modell?", en: "Which model?", fr: "Quel modèle ?" },
        }}
        lang={lang}
        value={model}
        models={models}
        text={text}
        onUpload={onUpload}
        onChange={setModel}
      />
      <label className="wizard-field">
        <span className="wizard-label">
          {text.aiKey}{" "}
          <a
            href="https://console.anthropic.com/settings/keys"
            target="_blank"
            rel="noopener noreferrer"
          >
            {text.aiGetKey}
          </a>
        </span>
        <input
          type="password"
          autoComplete="off"
          placeholder="sk-ant-…"
          value={key}
          onChange={(e) => setKey(e.target.value)}
        />
      </label>
      <label className="wizard-field wizard-check">
        <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
        <span className="wizard-label">{text.aiRemember}</span>
      </label>
      {note && <p className="wizard-error">{note}</p>}
      <footer>
        <button type="submit" className="button primary" disabled={busy || !key.trim()}>
          {busy ? <LoaderCircle className="spin" size={15} /> : <Bot size={15} />}{" "}
          {busy ? text.aiBusy : text.aiBuild}
        </button>
      </footer>
    </form>
  );
}
