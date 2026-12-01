// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Vite = development server + build tool for the editor.
// `npm run dev` serves the editor on http://localhost:5173.
// `npm run build` creates static files in dist/ that can be hosted anywhere
// (any web space, GitHub Pages, a folder on bimvibe). No server code needed.
//
// /api/... is only used in server mode (?engine=server) and is forwarded to
// `ifcwizard serve`.
import { defineConfig, type Plugin } from "vite";

/**
 * Content Security Policy for the built editor, as a <meta> tag because
 * static hosts like GitHub Pages can't send headers. It covers the page;
 * the Python worker loads its runtime itself (Pyodide, wheels).
 * The page may only load its own files and talk to its own site, so even an
 * injected script could not send data away. Not used by `npm run dev`
 * (the dev server needs inline scripts).
 */
const CSP = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'", // React style attributes
  "img-src 'self' data: blob:",
  // api.anthropic.com: only the optional "build with AI" in the wizard (user's own key).
  "connect-src 'self' https://api.anthropic.com",
  "worker-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'none'",
].join("; ");

function contentSecurityPolicy(): Plugin {
  return {
    name: "ifcwizard-csp",
    apply: "build",
    transformIndexHtml: (html) =>
      html.replace(
        "<meta charset",
        `<meta http-equiv="Content-Security-Policy" content="${CSP}" />\n    <meta name="referrer" content="no-referrer" />\n    <meta charset`,
      ),
  };
}
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react(), contentSecurityPolicy()],
  // Relative paths: the built editor works in any sub-folder (e.g. /tools/ifcwizard/).
  base: "./",
  worker: { format: "es" },
  server: {
    // the start screen bundles the example graphs from ../examples
    fs: { allow: [".."] },
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
