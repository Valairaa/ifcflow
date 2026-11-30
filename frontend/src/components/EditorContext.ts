// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Shared state that every node on the canvas needs, without storing it inside
// the nodes themselves (so running the graph does not touch the undo history).
import { createContext, useContext } from "react";
import type { Language } from "../i18n";
import type { Mode } from "../library";
import type { NodeResultJson } from "../types";

export interface EditorContextValue {
  /** Change a typed-in input value of a node. */
  setValue: (nodeId: string, port: string, value: unknown) => void;
  /** For each node id: names of inputs that have a wire (-> hide the widget). */
  connectedInputs: Map<string, Set<string>>;
  /** Results of the last run, by node id. */
  results: Record<string, NodeResultJson>;
  /** Names of the files in the workspace (suggested in file-path inputs). */
  files: string[];
  /** Put a file chosen in a node's 📂 dialog into the workspace; returns its name. */
  pickFile: (file: File) => Promise<string>;
  /** Let the browser save a workspace file (e.g. what "Save IFC" wrote). */
  downloadFile: (name: string) => void;
  /** Node whose stage of the work the 3D view shows (the "eye"), or null = final state. */
  viewNode: string | null;
  toggleViewNode: (nodeId: string) => void;
  /** UI language, used for node and port names. */
  lang: Language;
  /** "simple" (beginner) or "pro" (all tools, all options). */
  mode: Mode;
}

export const EditorContext = createContext<EditorContextValue>({
  setValue: () => undefined,
  connectedInputs: new Map(),
  results: {},
  files: [],
  pickFile: async (file) => file.name,
  downloadFile: () => undefined,
  viewNode: null,
  toggleViewNode: () => undefined,
  lang: "en",
  mode: "simple",
});

export const useEditor = () => useContext(EditorContext);
