// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Shared state that every node on the canvas needs, without storing it inside
// the nodes themselves (so running the graph does not touch the undo history).
import { createContext, useContext } from "react";
import type { Language } from "../i18n";
import type { NextStep } from "../guide";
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
  /** Add a node that fills an empty input (e.g. "Load IFC") and connect it. */
  addSource: (nodeId: string, port: string, typeId: string) => void;
  /** Select a node and move the view to it. */
  focusNode: (nodeId: string) => void;
  /** Show elements by GlobalId in the 3D view and zoom to them (e.g. a clash row). */
  focusGlobalIds: (globalIds: string[]) => void;
  /** Display name of a node type / of a node on the canvas. */
  typeLabel: (typeId: string) => string;
  nodeName: (nodeId: string) => string;
  /** UI language, used for node and port names. */
  lang: Language;
  /** "simple" (beginner) or "pro" (all tools, all options). */
  mode: Mode;
  /** Guided building: what can come after a node (see guide.ts), [] if nothing. */
  nextSteps: (nodeId: string) => NextStep[];
  /** Add a suggested next step after a node and wire it. */
  addNext: (nodeId: string, step: NextStep) => void;
  /** What can deliver the node's open inputs (see guide.ts), [] if nothing. */
  beforeSteps: (nodeId: string, optional: boolean) => NextStep[];
  /** Add a suggested step before a node (to its left) and wire it into the input. */
  addBefore: (nodeId: string, step: NextStep) => void;
  /** Search everything that fits after a node (null: the node has no output). */
  searchNext: ((nodeId: string) => void) | null;
  /** Exactly one node is selected (the "what next?" bar shows only then). */
  singleSelection: boolean;
}

export const EditorContext = createContext<EditorContextValue>({
  setValue: () => undefined,
  connectedInputs: new Map(),
  results: {},
  files: [],
  pickFile: async (file) => file.name,
  downloadFile: () => undefined,
  viewNode: null,
  addSource: () => undefined,
  focusNode: () => undefined,
  focusGlobalIds: () => undefined,
  typeLabel: (typeId) => typeId,
  nodeName: (nodeId) => nodeId,
  toggleViewNode: () => undefined,
  lang: "en",
  mode: "simple",
  nextSteps: () => [],
  addNext: () => undefined,
  beforeSteps: () => [],
  addBefore: () => undefined,
  searchNext: null,
  singleSelection: false,
});

export const useEditor = () => useContext(EditorContext);
