// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Colour names people type ("rot", "green", "#ff9500") -> a CSS colour.
// Same list as src/ifcwizard/colors.py, so the node, the legend and the 3D
// view agree.
export const NAMED_COLORS: Record<string, string> = {
  red: "#ff3b30",
  rot: "#ff3b30",
  rouge: "#ff3b30",
  orange: "#ff9500",
  yellow: "#ffcc00",
  gelb: "#ffcc00",
  jaune: "#ffcc00",
  green: "#34c759",
  grün: "#34c759",
  gruen: "#34c759",
  vert: "#34c759",
  mint: "#00c7be",
  teal: "#30b0c7",
  cyan: "#32ade6",
  blue: "#007aff",
  blau: "#007aff",
  bleu: "#007aff",
  indigo: "#5856d6",
  purple: "#af52de",
  violett: "#af52de",
  violet: "#af52de",
  lila: "#af52de",
  pink: "#ff2d55",
  rosa: "#ff2d55",
  rose: "#ff2d55",
  brown: "#a2845e",
  braun: "#a2845e",
  brun: "#a2845e",
  grey: "#8e8e93",
  gray: "#8e8e93",
  grau: "#8e8e93",
  gris: "#8e8e93",
  black: "#1d1d1f",
  schwarz: "#1d1d1f",
  noir: "#1d1d1f",
  white: "#f5f5f7",
  weiss: "#f5f5f7",
  weiß: "#f5f5f7",
  blanc: "#f5f5f7",
};

/** A CSS colour for a typed name or hex code, or null when it isn't a colour. */
export function cssColor(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const text = value.trim().toLowerCase();
  if (/^#([0-9a-f]{3}|[0-9a-f]{6})$/.test(text)) return text;
  return NAMED_COLORS[text] ?? null;
}
