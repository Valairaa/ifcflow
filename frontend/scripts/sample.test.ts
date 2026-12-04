// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Sample mode: which elements are in the box, and the graph that runs on the sample.
// Run with `npm test` (Node's own test runner, no extra dependency).
import assert from "node:assert/strict";
import { test } from "node:test";
import { sampleIds } from "../src/engine/ifclite.ts";
import { modelPaths, onSamples } from "../src/useSample.ts";
import type { GraphJson } from "../src/types.ts";

/** 10 x 10 elements of 1 m, ids 0..99 row by row. */
function grid(): Map<number, number[]> {
  const boxes = new Map<number, number[]>();
  for (let i = 0; i < 100; i++) {
    const [x, y] = [i % 10, Math.floor(i / 10)];
    boxes.set(i, [x, y, x + 1, y + 1]);
  }
  return boxes;
}

test("a sample is a square around a random element", () => {
  const ids = sampleIds(grid(), 9, () => 0.55); // element 55: x 5, y 5
  assert.deepEqual(
    [...ids].sort((a, b) => a - b),
    [44, 45, 46, 54, 55, 56, 64, 65, 66],
  );
});

test("a small model is its own sample", () => {
  assert.equal(sampleIds(grid(), 300).length, 100);
  assert.deepEqual(sampleIds(new Map(), 300), []);
});

const graph: GraphJson = {
  format_version: 1,
  nodes: [
    {
      id: "a",
      type: "ifc.load",
      values: { path: "big.ifc" },
      position: { x: 0, y: 0 },
      enabled: true,
    },
    {
      id: "b",
      type: "ifc.load",
      values: { path: "big.ifc" },
      position: { x: 0, y: 0 },
      enabled: true,
    },
    {
      id: "c",
      type: "ifc.load",
      values: { path: "off.ifc" },
      position: { x: 0, y: 0 },
      enabled: false,
    },
    {
      id: "d",
      type: "ifc.select",
      values: { query: "IfcWall" },
      position: { x: 0, y: 0 },
      enabled: true,
    },
  ],
  edges: [],
};

test("the run opens the sample instead of the model", () => {
  assert.deepEqual(modelPaths(graph.nodes), ["big.ifc"]);
  const sample = { path: "big.sample.ifc", elements: 280 };
  const run = onSamples(graph, { "big.ifc": sample });
  assert.deepEqual(
    run?.nodes.map((n) => n.values.path ?? n.values.query),
    ["big.sample.ifc", "big.sample.ifc", "off.ifc", "IfcWall"],
  );
  assert.equal(graph.nodes[0].values.path, "big.ifc"); // the graph itself stays as it is
});

test("no run before the sample is made", () => {
  assert.equal(onSamples(graph, {}), null);
});
