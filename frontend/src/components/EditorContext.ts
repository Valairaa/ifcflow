// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Shared state that every node on the canvas needs, without storing it inside
// the nodes themselves (so running the graph does not touch the undo history).
import { createContext, useContext } from "react";
import type { NodeResultJson } from "../types";

export interface EditorContextValue {
  /** Change a typed-in input value of a node. */
  setValue: (nodeId: string, port: string, value: unknown) => void;
  /** For each node id: names of inputs that have a wire (-> hide the widget). */
  connectedInputs: Map<string, Set<string>>;
  /** Results of the last run, by node id. */
  results: Record<string, NodeResultJson>;
}

export const EditorContext = createContext<EditorContextValue>({
  setValue: () => undefined,
  connectedInputs: new Map(),
  results: {},
});

export const useEditor = () => useContext(EditorContext);
