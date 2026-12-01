// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Entry point: mounts the editor into <div id="root"> in index.html.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";
import { initTheme } from "./theme";

// The app was called IfcFlow until 2026-12: keep settings and autosaves that
// were saved under the old name (each key keeps its suffix, e.g. "@host").
try {
  for (const key of Object.keys(localStorage)) {
    if (!key.startsWith("ifcflow.")) continue;
    const renamed = `ifcwizard.${key.slice("ifcflow.".length)}`;
    const value = localStorage.getItem(key);
    if (value !== null && localStorage.getItem(renamed) === null)
      localStorage.setItem(renamed, value);
    localStorage.removeItem(key);
  }
} catch {
  // storage blocked (e.g. a sandboxed frame): nothing to move
}

initTheme(); // before the first render: no flash of the wrong colours

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
