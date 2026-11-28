// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Vite = development server + build tool for the editor.
// `npm run dev` serves the editor on http://localhost:5173 and forwards every
// request to /api/... to the Python backend started with `ifcflow serve`.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
