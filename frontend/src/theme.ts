// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Light / dark appearance. "system" follows the operating system and changes
// along with it. The choice is remembered in this browser. The CSS reads
// <html data-theme="light|dark"> (see styles.css).

export type ThemeChoice = "light" | "dark" | "system";
export type Theme = "light" | "dark";

const KEY = "ifcwizard.theme";
const darkQuery = () => window.matchMedia?.("(prefers-color-scheme: dark)");
const listeners = new Set<(theme: Theme) => void>();

export function savedTheme(): ThemeChoice {
  const saved = localStorage.getItem(KEY);
  return saved === "light" || saved === "dark" ? saved : "system";
}

export function resolveTheme(choice: ThemeChoice): Theme {
  if (choice !== "system") return choice;
  return darkQuery()?.matches ? "dark" : "light";
}

export function currentTheme(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

/** Apply and remember a choice; tells listeners (e.g. the 3D view) about the change. */
export function applyTheme(choice: ThemeChoice, remember = true): void {
  const theme = resolveTheme(choice);
  document.documentElement.dataset.theme = theme;
  if (remember) {
    if (choice === "system") localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, choice);
  }
  for (const listener of listeners) listener(theme);
}

/** Call fn whenever the theme changes. Returns a function to stop listening. */
export function onThemeChange(fn: (theme: Theme) => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

/** At start: apply the saved choice and follow the system while "system" is chosen. */
export function initTheme(): void {
  applyTheme(savedTheme(), false);
  darkQuery()?.addEventListener("change", () => {
    if (savedTheme() === "system") applyTheme("system", false);
  });
}
