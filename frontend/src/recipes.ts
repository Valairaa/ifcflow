// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Wizard recipes: ready-made graphs for common tasks (base quantities, storey
// names, layer model, zone model, ...), filled in from a few plain-language
// answers. The recipes live in recipes/recipes.json, shared with Python
// (src/ifcwizard/recipes.py, tested by tests/test_recipes.py on the sample
// building). Placeholders in node values:
//   "{{id}}"            the whole value -> the answer as it is (number, table ...)
//   "... {{id}} ..."    inside text     -> the answer as text
//   {{model}} / {{stem}}  the chosen IFC file / its name without ".ifc"
// Keep fillValue() in sync with _fill() in recipes.py.
import data from "../../recipes/recipes.json";
import type { Language } from "./i18n";
import type { GraphJson } from "./types";

export type Texts = Record<Language, string>;

export interface Question {
  id: string;
  kind: "model" | "text" | "number" | "boolean" | "choice" | "table";
  label: Texts;
  help?: Texts;
  default?: unknown;
  options?: string[];
  unit?: string;
}

export interface Recipe {
  id: string;
  icon: string;
  color: string;
  title: Texts;
  text: Texts;
  keywords: string[];
  questions: Question[];
  graph: GraphJson;
}

export const RECIPES = (data as unknown as { recipes: Recipe[] }).recipes;

export type Answers = Record<string, unknown>;

/** Default answers of a recipe (the model is chosen separately). */
export function defaultAnswers(recipe: Recipe): Answers {
  return Object.fromEntries(recipe.questions.map((q) => [q.id, structuredClone(q.default)]));
}

const PLACEHOLDER = /\{\{(\w+)\}\}/g;

function fillValue(value: unknown, answers: Answers): unknown {
  if (typeof value === "string") {
    const whole = /^\{\{(\w+)\}\}$/.exec(value);
    if (whole) return structuredClone(answers[whole[1]]);
    return value.replace(PLACEHOLDER, (_, id: string) => String(answers[id] ?? ""));
  }
  if (Array.isArray(value)) return value.map((v) => fillValue(v, answers));
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, fillValue(v, answers)]));
  }
  return value;
}

/** A graph (e.g. built by the AI) with {{model}} / {{stem}} filled in. */
export function fillModel(graph: GraphJson, model: string): GraphJson {
  const answers = { model, stem: model.replace(/\.ifc(zip|xml)?$/i, "") };
  return {
    ...graph,
    nodes: graph.nodes.map((n) => ({
      ...n,
      values: fillValue(n.values, answers) as Record<string, unknown>,
    })),
  };
}

const NODE_WIDTH = 260;
const NODE_HEIGHT = 170;

/** The recipe's graph with the answers filled in, framed and titled. */
export function buildRecipeGraph(recipe: Recipe, answers: Answers, lang: Language): GraphJson {
  const model = String(answers.model ?? "model.ifc");
  const filled: Answers = {
    ...answers,
    model,
    stem: model.replace(/\.ifc(zip|xml)?$/i, ""),
  };
  const nodes = recipe.graph.nodes.map((node) => ({
    ...node,
    values: fillValue(node.values, filled) as Record<string, unknown>,
  }));
  const xs = nodes.map((n) => n.position.x);
  const ys = nodes.map((n) => n.position.y);
  const frame = {
    id: `wizard-${recipe.id}`,
    title: recipe.title[lang],
    color: recipe.color,
    x: Math.min(...xs) - 40,
    y: Math.min(...ys) - 70,
    width: Math.max(...xs) - Math.min(...xs) + NODE_WIDTH + 80,
    height: Math.max(...ys) - Math.min(...ys) + NODE_HEIGHT + 110,
  };
  return { ...recipe.graph, nodes, frames: [frame] };
}

/** Lower case without accents: "Räume" and "raume" match. */
function normalise(text: string): string {
  return text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
}

/**
 * Recipes ordered by how well they fit a sentence such as "ich möchte die
 * Geschosse umbenennen". Works offline: keywords and titles in DE/EN/FR.
 * Returns [] when nothing fits; without text all recipes in their order.
 */
export function rankRecipes(text: string): Recipe[] {
  const words = normalise(text)
    .split(/[^a-z0-9.-]+/)
    .filter((w) => w.length >= 2);
  if (words.length === 0) return RECIPES;
  const scored = RECIPES.map((recipe, index) => {
    const keywords = recipe.keywords.map(normalise);
    const titles = Object.values(recipe.title).map(normalise).join(" ");
    let score = 0;
    for (const word of words) {
      if (keywords.includes(word)) score += 3;
      else if (word.length >= 4 && keywords.some((k) => k.startsWith(word) || word.startsWith(k)))
        score += 2;
      else if (word.length >= 4 && titles.includes(word)) score += 1;
    }
    return { recipe, score, index };
  });
  return scored
    .filter((s) => s.score > 0)
    .sort((a, b) => b.score - a.score || a.index - b.index)
    .map((s) => s.recipe);
}
