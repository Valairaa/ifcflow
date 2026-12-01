// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Ways to keep and move a graph WITHOUT accounts or a server:
//
//   * autosave   -> the browser's localStorage (survives a reload, same browser only)
//   * share link -> the graph, gzip-compressed, in the part of the URL after "#".
//                   Browsers never send that part to the server, so the graph
//                   stays private between the people who have the link.
//   * clipboard  -> plain JSON text (see App.tsx, copy/paste events)
//   * download   -> a .json file (see App.tsx)
import type { GraphJson } from "./types";

import { hostOrigin } from "./embed";

/**
 * Embedded in another site (?host=...): that site gets its own autosave.
 * Otherwise any site could embed IFC Wizard and read the graph the user last
 * worked on (file names, rules, values) through the embedding API.
 */
function autosaveKey(): string {
  const host = hostOrigin();
  return host ? `ifcwizard.autosave@${host}` : "ifcwizard.autosave";
}
const HASH_PREFIX = "#g=";

// --- Autosave ------------------------------------------------------------------------

export function saveAutosave(graph: GraphJson): void {
  try {
    localStorage.setItem(autosaveKey(), JSON.stringify(graph));
  } catch {
    // storage full or disabled (private mode): autosave is a convenience only
  }
}

export function loadAutosave(): GraphJson | null {
  try {
    const text = localStorage.getItem(autosaveKey());
    return text ? (JSON.parse(text) as GraphJson) : null;
  } catch {
    return null;
  }
}

// --- Share link ----------------------------------------------------------------------

async function gzip(text: string): Promise<Uint8Array> {
  const stream = new Blob([text]).stream().pipeThrough(new CompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

async function gunzip(bytes: Uint8Array): Promise<string> {
  const stream = new Blob([new Uint8Array(bytes)])
    .stream()
    .pipeThrough(new DecompressionStream("gzip"));
  return new Response(stream).text();
}

function toBase64Url(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function fromBase64Url(text: string): Uint8Array {
  const binary = atob(text.replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(binary, (c) => c.charCodeAt(0));
}

/** A link to the current page that contains the whole graph. */
export async function createShareLink(graph: GraphJson): Promise<string> {
  const url = new URL(window.location.href);
  url.hash = HASH_PREFIX.slice(1) + toBase64Url(await gzip(JSON.stringify(graph)));
  return url.href;
}

/** The graph from the current URL, or null if there is none (or it is broken). */
export async function readGraphFromLink(): Promise<GraphJson | null> {
  const hash = window.location.hash;
  if (!hash.startsWith(HASH_PREFIX)) return null;
  try {
    return JSON.parse(await gunzip(fromBase64Url(hash.slice(HASH_PREFIX.length))));
  } catch {
    return null;
  }
}

// --- Helpers -------------------------------------------------------------------------

export function looksLikeGraph(data: unknown): data is GraphJson {
  const graph = data as GraphJson | null;
  return Boolean(graph && Array.isArray(graph.nodes) && Array.isArray(graph.edges));
}

/** Give every node a new id (for pasting the same nodes twice). */
export function withNewIds(
  graph: GraphJson,
  newId: () => string,
  offset = { x: 40, y: 40 },
): GraphJson {
  const ids = new Map(graph.nodes.map((n) => [n.id, newId()]));
  return {
    ...graph,
    nodes: graph.nodes.map((n) => ({
      ...n,
      id: ids.get(n.id)!,
      position: { x: n.position.x + offset.x, y: n.position.y + offset.y },
    })),
    edges: graph.edges
      .filter((e) => ids.has(e.source) && ids.has(e.target))
      .map((e) => ({ ...e, source: ids.get(e.source)!, target: ids.get(e.target)! })),
  };
}
