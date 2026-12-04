// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// "What comes before?" for a wired input: the steps that fit in between.
import assert from "node:assert/strict";
import { test } from "node:test";
import { betweenSteps } from "../src/between.ts";
import type { NextStep } from "../src/guide.ts";
import type { NodeSpec } from "../src/types.ts";

const spec = (type_id: string, outputs: [string, string][]) =>
  ({ type_id, outputs: outputs.map(([name, type]) => ({ name, type })) }) as unknown as NodeSpec;

// after "Find Walls" (elements): Filter, Elements to Table, Set Property
const afterSelect: NextStep[] = [
  {
    spec: spec("ifc.filter", [
      ["elements", "element"],
      ["rejected", "element"],
    ]),
    from: "elements",
    to: "elements",
  },
  { spec: spec("data.elements_to_table", [["table", "any"]]), from: "elements", to: "elements" },
  { spec: spec("ifc.set_property", [["elements", "element"]]), from: "elements", to: "elements" },
];

test("steps that give the same kind of thing fit in between", () => {
  const steps = betweenSteps(
    afterSelect,
    { name: "elements", type: "element" },
    "ifc.set_property",
    "x",
  );
  assert.deepEqual(
    steps.map((s) => [s.spec.type_id, s.via, s.from, s.to]),
    [["ifc.filter", "elements", "elements", "elements"]], // not the table, not the same step
  );
});

test("an output of another name fits too", () => {
  const steps = betweenSteps(afterSelect, { name: "products", type: "element" }, "x.assign", "x");
  assert.deepEqual(
    steps.map((s) => [s.spec.type_id, s.from]),
    [
      ["ifc.filter", "elements"],
      ["ifc.set_property", "elements"],
    ],
  );
});
