// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Optional: build a graph from a free-text request with Claude, for tasks the
// wizard's recipes don't cover. Runs only when the user enters their OWN
// Anthropic API key; the browser talks to api.anthropic.com directly (there is
// no IFC Wizard server).
//
// What is sent: the user's sentence and the catalogue of the built-in nodes
// (names, ports, descriptions). NOT sent: the model, file names, results.
// The model file is a placeholder ({{model}}) that the editor fills in.
//
// The answer is a JSON graph (structured output). It is checked against the
// real node specs before it reaches the canvas: unknown nodes, ports and
// wires are dropped, values must be valid JSON.
import type Anthropic from "@anthropic-ai/sdk";
import { isAdvanced } from "./library";
import type { GraphJson, NodeSpec } from "./types";

export const MODEL = "claude-opus-5-5";
const KEY_STORAGE = "ifcwizard.anthropicKey";

/** The key remembered in this browser (only if the user ticked "remember"). */
export function savedKey(): string {
  try {
    return localStorage.getItem(KEY_STORAGE) ?? "";
  } catch {
    return "";
  }
}

export function rememberKey(key: string | null): void {
  try {
    if (key) localStorage.setItem(KEY_STORAGE, key);
    else localStorage.removeItem(KEY_STORAGE);
  } catch {
    // storage blocked: the key lives only in memory
  }
}

/** One line per node type the model may use (the hand-written, friendly nodes). */
function catalogue(specs: NodeSpec[]): string {
  const port = (p: NodeSpec["inputs"][number]) => {
    let text = `${p.name}:${p.type}`;
    if (p.access === "list") text += "[list]";
    if (p.options) text += ` one of ${JSON.stringify(p.options)}`;
    else if (p.default !== null && p.default !== undefined) text += `=${JSON.stringify(p.default)}`;
    if (p.optional) text += " (optional)";
    return text;
  };
  return specs
    .filter((s) => !isAdvanced(s) && !s.runs_code && !s.blocked)
    .map(
      (s) =>
        `${s.type_id} — ${s.label}: ${s.description}\n  in: ${s.inputs.map(port).join("; ") || "-"}\n  out: ${s.outputs.map((p) => `${p.name}:${p.type}`).join("; ")}`,
    )
    .join("\n");
}

const SYSTEM = `You build node graphs for IFC Wizard, a visual programming tool for IFC building models (IfcOpenShell running in the browser). Users are architects and planners, not programmers.

Turn the user's request into a small graph of the nodes listed below:
- Use only the node types listed, with their exact input and output port names.
- A wire goes from an output to an input of a compatible type ("any" fits everything). An input gets either a wire or a value, not both.
- Give values only for inputs that need something other than the default. Each value is JSON text, e.g. "\\"IfcWall\\"", "0.5", "true" or a JSON array/object.
- The user's IFC file: an ifc.load node whose path is "{{model}}". Never invent other file names for inputs.
- Nodes that change the model pass the model on through their "file" output; chain them in order and end with ifc.save (path like "{{stem}}_result.ifc") when the model was changed.
- To show results, wire them into params.panel. Exports (Excel, CSV) go through data.write_table.
- Keep it as small as possible; ids are short words like "load", "walls", "save".
- If the request can't be done with these nodes, set possible to false, return no nodes, and explain why in the user's language.
- explanation: one or two short sentences in the user's language saying what the graph does. title: 2-5 words in the user's language.`;

const SCHEMA = {
  type: "object",
  properties: {
    possible: { type: "boolean" },
    title: { type: "string" },
    explanation: { type: "string" },
    nodes: {
      type: "array",
      items: {
        type: "object",
        properties: {
          id: { type: "string" },
          type: { type: "string" },
          values: {
            type: "array",
            items: {
              type: "object",
              properties: { port: { type: "string" }, json: { type: "string" } },
              required: ["port", "json"],
              additionalProperties: false,
            },
          },
        },
        required: ["id", "type", "values"],
        additionalProperties: false,
      },
    },
    edges: {
      type: "array",
      items: {
        type: "object",
        properties: {
          source: { type: "string" },
          source_port: { type: "string" },
          target: { type: "string" },
          target_port: { type: "string" },
        },
        required: ["source", "source_port", "target", "target_port"],
        additionalProperties: false,
      },
    },
  },
  required: ["possible", "title", "explanation", "nodes", "edges"],
  additionalProperties: false,
} as const;

interface Answer {
  possible: boolean;
  title: string;
  explanation: string;
  nodes: { id: string; type: string; values: { port: string; json: string }[] }[];
  edges: { source: string; source_port: string; target: string; target_port: string }[];
}

export interface AiResult {
  graph: GraphJson | null;
  title: string;
  explanation: string;
  /** What was dropped because it didn't fit the real nodes. */
  dropped: string[];
}

/** Why a request failed, in words for the user (no stack traces). */
export class AiError extends Error {
  constructor(
    message: string,
    readonly kind: "key" | "limit" | "refused" | "network" | "other",
  ) {
    super(message);
  }
}

const COLUMN = 300;
const ROW = 190;

/** Check the answer against the real nodes and lay the graph out left to right. */
export function toGraph(answer: Answer, specs: NodeSpec[]): AiResult {
  const byType = new Map(specs.map((s) => [s.type_id, s]));
  const dropped: string[] = [];
  const nodes = new Map<string, { type: string; values: Record<string, unknown> }>();
  for (const node of answer.nodes) {
    const spec = byType.get(node.type);
    // Never code nodes from the AI (docs/SECURITY.md §4.2), even if it names one.
    if (!spec || spec.runs_code || spec.blocked || nodes.has(node.id)) {
      dropped.push(`${node.type} (${node.id})`);
      continue;
    }
    const values: Record<string, unknown> = {};
    for (const { port, json } of node.values) {
      if (!spec.inputs.some((p) => p.name === port)) {
        dropped.push(`${node.id}.${port}`);
        continue;
      }
      try {
        values[port] = JSON.parse(json);
      } catch {
        values[port] = json; // plain text without quotes
      }
    }
    nodes.set(node.id, { type: node.type, values });
  }
  const edges = answer.edges.filter((e) => {
    const source = nodes.get(e.source);
    const target = nodes.get(e.target);
    const ok =
      source &&
      target &&
      byType.get(source.type)!.outputs.some((p) => p.name === e.source_port) &&
      byType.get(target.type)!.inputs.some((p) => p.name === e.target_port);
    if (!ok) dropped.push(`${e.source}.${e.source_port} → ${e.target}.${e.target_port}`);
    return ok;
  });
  if (nodes.size === 0) {
    return { graph: null, title: answer.title, explanation: answer.explanation, dropped };
  }

  // Columns by the longest chain of wires leading to a node.
  const depth = new Map<string, number>([...nodes.keys()].map((id) => [id, 0]));
  for (let pass = 0; pass < nodes.size; pass++) {
    for (const e of edges)
      depth.set(e.target, Math.max(depth.get(e.target)!, depth.get(e.source)! + 1));
  }
  const rows = new Map<number, number>();
  const placed = [...nodes.entries()].map(([id, node]) => {
    const column = Math.min(depth.get(id)!, nodes.size);
    const row = rows.get(column) ?? 0;
    rows.set(column, row + 1);
    return {
      id,
      type: node.type,
      values: node.values,
      position: { x: column * COLUMN, y: row * ROW },
      enabled: true,
    };
  });
  const width = Math.max(...placed.map((n) => n.position.x)) + 340;
  const height = Math.max(...placed.map((n) => n.position.y)) + 280;
  return {
    graph: {
      format_version: 1,
      nodes: placed,
      edges,
      frames: [{ id: "ai", title: answer.title, color: "#5e5ce6", x: -40, y: -70, width, height }],
    },
    title: answer.title,
    explanation: answer.explanation,
    dropped,
  };
}

/** Ask Claude for a graph. Throws AiError with a message for the user. */
export async function generateGraph(
  apiKey: string,
  request: string,
  specs: NodeSpec[],
): Promise<AiResult> {
  // Loaded only when used: everybody else never downloads the SDK.
  const { default: AnthropicClient } = await import("@anthropic-ai/sdk");
  // The key is the user's own and stays in this browser; there is no server
  // that could hold it for them, hence "allow browser".
  const client = new AnthropicClient({ apiKey, dangerouslyAllowBrowser: true, maxRetries: 2 });
  let response: Anthropic.Beta.BetaMessage;
  try {
    response = await client.beta.messages.create({
      model: MODEL,
      max_tokens: 16000,
      // If a safety classifier declines, the API retries on a fallback model.
      betas: ["server-side-fallback-2026-07-01"],
      fallbacks: "default",
      output_config: { effort: "medium", format: { type: "json_schema", schema: SCHEMA } },
      system: [
        { type: "text", text: SYSTEM },
        // The catalogue is the same on every request: cached after the first one.
        {
          type: "text",
          text: `Available nodes:\n${catalogue(specs)}`,
          cache_control: { type: "ephemeral" },
        },
      ],
      messages: [{ role: "user", content: request }],
    });
  } catch (error) {
    if (error instanceof AnthropicClient.AuthenticationError)
      throw new AiError("The API key was not accepted.", "key");
    if (error instanceof AnthropicClient.PermissionDeniedError)
      throw new AiError("This API key may not use this model.", "key");
    if (error instanceof AnthropicClient.RateLimitError)
      throw new AiError("Too many requests right now. Try again in a minute.", "limit");
    if (error instanceof AnthropicClient.APIConnectionError)
      throw new AiError("No connection to api.anthropic.com.", "network");
    if (error instanceof AnthropicClient.APIError)
      throw new AiError(`The request failed (${error.status}).`, "other");
    throw error;
  }
  if (response.stop_reason === "refusal")
    throw new AiError("Claude declined this request.", "refused");
  if (response.stop_reason === "max_tokens")
    throw new AiError("The answer got too long. Describe a smaller task.", "other");
  const text = response.content.find((b) => b.type === "text");
  if (!text || text.type !== "text") throw new AiError("No answer came back.", "other");
  let answer: Answer;
  try {
    answer = JSON.parse(text.text) as Answer;
  } catch {
    throw new AiError("The answer was not a valid graph.", "other");
  }
  if (!answer.possible) {
    return { graph: null, title: answer.title, explanation: answer.explanation, dropped: [] };
  }
  return toGraph(answer, specs);
}
