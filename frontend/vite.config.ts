// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Vite = development server + build tool for the editor.
// `npm run dev` serves the editor on http://localhost:5173.
// `npm run build` creates static files in dist/ that can be hosted anywhere
// (any web space, GitHub Pages, a folder on bimvibe). No server code needed.
//
// /api/... is only used in server mode (?engine=server) and is forwarded to
// `ifcflow serve`.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Relative paths: the built editor works in any sub-folder (e.g. /tools/ifcflow/).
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
