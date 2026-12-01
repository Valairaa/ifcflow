// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Example graphs for the start screen. They are the same files as in
// examples/ (tested by tests/test_examples.py) and bundled into the editor.
// Examples that need a model get examples/sample_model.ifc into the workspace.
import { BrickWall, Combine, FileSpreadsheet, Scale, Zap, type LucideIcon } from "lucide-react";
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
  icon: LucideIcon;
  color: string;
  title: TranslationKey;
  text: TranslationKey;
  graph: GraphJson;
  needsSampleModel: boolean;
}

export const SAMPLE_MODEL = { name: "sample_model.ifc", url: sampleModelUrl };

export const EXAMPLES: Example[] = [
  {
    id: "ifc-to-excel",
    icon: FileSpreadsheet,
    color: "#34c759",
    title: "exExcelTitle",
    text: "exExcelText",
    graph: ifcToExcel as GraphJson,
    needsSampleModel: true,
  },
  {
    id: "clash",
    icon: Zap,
    color: "#ff3b30",
    title: "exClashTitle",
    text: "exClashText",
    graph: clashPipesWalls as GraphJson,
    needsSampleModel: true,
  },
  {
    id: "merge-walls",
    icon: Combine,
    color: "#00c7be",
    title: "exMergeTitle",
    text: "exMergeText",
    graph: mergeWalls as GraphJson,
    needsSampleModel: true,
  },
  {
    id: "rules",
    icon: Scale,
    color: "#ff2d55",
    title: "exRulesTitle",
    text: "exRulesText",
    graph: rulesFromTable as GraphJson,
    needsSampleModel: false,
  },
  {
    id: "create-walls",
    icon: BrickWall,
    color: "#ff9500",
    title: "exWallsTitle",
    text: "exWallsText",
    graph: createWalls as GraphJson,
    needsSampleModel: false,
  },
];
