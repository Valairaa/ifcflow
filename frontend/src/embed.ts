// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Embedding API: lets a host website (e.g. bimvibe) put IFC Wizard into an
// <iframe> and talk to it with window.postMessage. See docs/EMBEDDING.md.
//
// Security: messages are only accepted from, and only sent to, the origin
// given in the URL parameter ?host=https://your-site.example
// Without that parameter the embedding API is switched off.
import type { GraphJson, NodeResultJson } from "./types";
import type { WorkspaceFile } from "./engine";

/** Messages the host can send to IFC Wizard. */
export type HostMessage =
  | { type: "ifcwizard:load-graph"; graph: GraphJson }
  | { type: "ifcwizard:add-file"; name: string; data: ArrayBuffer }
  | { type: "ifcwizard:run" }
  | { type: "ifcwizard:get-graph"; requestId?: string }
  | { type: "ifcwizard:get-file"; name: string; requestId?: string };

/** Messages IFC Wizard sends to the host. */
export type EditorMessage =
  | { type: "ifcwizard:ready"; version: string; nodeCount: number }
  | { type: "ifcwizard:graph-changed"; graph: GraphJson }
  | { type: "ifcwizard:run-finished"; results: Record<string, NodeResultJson> }
  | { type: "ifcwizard:files-changed"; files: WorkspaceFile[] }
  | { type: "ifcwizard:graph"; requestId?: string; graph: GraphJson }
  | { type: "ifcwizard:file"; requestId?: string; name: string; data: ArrayBuffer }
  | { type: "ifcwizard:error"; requestId?: string; message: string };

export interface EmbedHandlers {
  loadGraph: (graph: GraphJson) => void;
  addFile: (name: string, data: Uint8Array) => Promise<void>;
  run: () => void;
  getGraph: () => GraphJson;
  readFile: (name: string) => Promise<Uint8Array>;
}

/** The allowed host origin, or null when IFC Wizard is not embedded. */
export function hostOrigin(): string | null {
  const host = new URLSearchParams(window.location.search).get("host");
  if (!host || window.parent === window) return null;
  try {
    return new URL(host).origin;
  } catch {
    return null;
  }
}

/** Send a message to the host (does nothing when not embedded). */
export function notifyHost(message: EditorMessage, transfer: Transferable[] = []): void {
  const origin = hostOrigin();
  if (origin) window.parent.postMessage(message, origin, transfer);
}

/** Start listening for host messages. Returns a function that stops listening. */
export function listenToHost(handlers: () => EmbedHandlers): () => void {
  const origin = hostOrigin();
  if (!origin) return () => undefined;

  const onMessage = async (event: MessageEvent<HostMessage>) => {
    if (event.origin !== origin || event.source !== window.parent) return; // ignore strangers
    const msg = event.data;
    const h = handlers();
    const requestId = "requestId" in msg ? msg.requestId : undefined;
    try {
      switch (msg.type) {
        case "ifcwizard:load-graph":
          h.loadGraph(msg.graph);
          break;
        case "ifcwizard:add-file":
          await h.addFile(msg.name, new Uint8Array(msg.data));
          break;
        case "ifcwizard:run":
          h.run();
          break;
        case "ifcwizard:get-graph":
          notifyHost({ type: "ifcwizard:graph", requestId, graph: h.getGraph() });
          break;
        case "ifcwizard:get-file": {
          const bytes = await h.readFile(msg.name);
          const data = new Uint8Array(bytes).buffer;
          notifyHost({ type: "ifcwizard:file", requestId, name: msg.name, data }, [data]);
          break;
        }
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      notifyHost({ type: "ifcwizard:error", requestId, message });
    }
  };
  window.addEventListener("message", onMessage);
  return () => window.removeEventListener("message", onMessage);
}
