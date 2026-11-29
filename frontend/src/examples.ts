// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Example graphs for the start screen. They are the same files as in
// examples/ (tested by tests/test_examples.py) and bundled into the editor.
// Examples that need a model get examples/sample_model.ifc into the workspace.
import type { TranslationKey } from "./i18n";
import type { GraphJson } from "./types";
import createWalls from "../../examples/create_walls.json";
import rulesFromTable from "../../examples/rules_from_table.json";
import ifcToExcel from "../../examples/ifc_to_excel.json";
import clashPipesWalls from "../../examples/clash_pipes_walls.json";
import mergeWalls from "../../examples/merge_walls.json";
import sampleModelUrl from "../../examples/sample_model.ifc?url";

export interface Example {
  id: string;
  icon: string;
  title: TranslationKey;
  text: TranslationKey;
  graph: GraphJson;
  needsSampleModel: boolean;
}

export const SAMPLE_MODEL = { name: "sample_model.ifc", url: sampleModelUrl };

export const EXAMPLES: Example[] = [
  {
    id: "ifc-to-excel",
    icon: "📤",
    title: "exExcelTitle",
    text: "exExcelText",
    graph: ifcToExcel as GraphJson,
    needsSampleModel: true,
  },
  {
    id: "clash",
    icon: "💥",
    title: "exClashTitle",
    text: "exClashText",
    graph: clashPipesWalls as GraphJson,
    needsSampleModel: true,
  },
  {
    id: "merge-walls",
    icon: "🧊",
    title: "exMergeTitle",
    text: "exMergeText",
    graph: mergeWalls as GraphJson,
    needsSampleModel: true,
  },
  {
    id: "rules",
    icon: "⚖",
    title: "exRulesTitle",
    text: "exRulesText",
    graph: rulesFromTable as GraphJson,
    needsSampleModel: false,
  },
  {
    id: "create-walls",
    icon: "🧱",
    title: "exWallsTitle",
    text: "exWallsText",
    graph: createWalls as GraphJson,
    needsSampleModel: false,
  },
];
