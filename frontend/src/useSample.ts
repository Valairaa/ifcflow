// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Sample mode: build and test the nodes on a few hundred elements of a big
// model, then run them on the whole model with one click. The sample is a
// random box (a column through all storeys); a new one is a click away. The
// graph is not changed: only the run reads "x.sample.ifc" instead of "x.ifc".
import { useCallback, useEffect, useMemo, useState } from "react";
import type { EngineClient, Sample } from "./engine";
import type { GraphJson } from "./types";

/** Elements per sample: small runs in seconds, large still shows most kinds of elements. */
export const SAMPLE_SIZES = [100, 300, 1000];
const LOAD = "ifc.load";

type NodeJson = Pick<GraphJson["nodes"][number], "type" | "values" | "enabled">;

/** The IFC files the graph opens (Load IFC). */
export function modelPaths(nodes: NodeJson[]): string[] {
  const paths = nodes
    .filter((n) => n.type === LOAD && n.enabled !== false)
    .map((n) => n.values.path)
    .filter((p): p is string => typeof p === "string" && /\.ifc$/i.test(p));
  return [...new Set(paths)];
}

/** The graph on the samples; null while one of them is still being made. */
export function onSamples(graph: GraphJson, samples: Record<string, Sample>): GraphJson | null {
  if (modelPaths(graph.nodes).some((p) => !samples[p])) return null;
  const nodes = graph.nodes.map((n) =>
    n.type === LOAD && typeof n.values.path === "string" && samples[n.values.path]
      ? { ...n, values: { ...n.values, path: samples[n.values.path].path } }
      : n,
  );
  return { ...graph, nodes };
}

export function useSample(
  engine: EngineClient,
  paths: string[],
  ready: boolean,
  onError: (message: string) => void,
) {
  const [size, setSize] = useState<number | null>(null); // null: the whole model
  const [samples, setSamples] = useState<Record<string, Sample>>({});
  const [drawn, setDrawn] = useState(0); // counts the samples made: a new box, a new run
  const pathKey = paths.join("\n"); // a new array on every edit, the same files

  const missing = size === null ? undefined : pathKey.split("\n").find((p) => p && !samples[p]);

  useEffect(() => {
    const path = missing;
    if (size === null || !engine.sample || !ready || !path) return;
    let cancelled = false;
    engine
      .sample(path, size)
      .then((made) => {
        if (cancelled) return;
        setSamples((now) => ({ ...now, [path]: made }));
        setDrawn((n) => n + 1);
      })
      .catch((err) => {
        if (cancelled) return;
        setSize(null); // back to the whole model, the editor keeps working
        onError(err instanceof Error ? err.message : String(err));
      });
    return () => {
      cancelled = true;
    };
  }, [engine, size, missing, ready, onError]);

  // Python was started again (it crashed): its files, the samples too, are gone
  useEffect(() => {
    if (!ready) setSamples({});
  }, [ready]);

  /** A size, or null for the whole model; each choice draws a new box. */
  const choose = useCallback((next: number | null) => {
    setSize(next);
    setSamples({});
  }, []);
  const active = size !== null;
  const elements = Object.values(samples).reduce((sum, s) => sum + s.elements, 0);
  return useMemo(
    () => ({
      available: Boolean(engine.sample),
      size,
      busy: missing !== undefined,
      elements,
      /** For the run: the graph on the samples (null: wait), or unchanged. */
      apply: (graph: GraphJson) => (active ? onSamples(graph, samples) : graph),
      choose,
      redraw: () => setSamples({}),
      /** Changes when the run must be done again (a new sample file). */
      key: active ? drawn : null,
    }),
    [engine, size, active, missing, elements, samples, choose, drawn],
  );
}
