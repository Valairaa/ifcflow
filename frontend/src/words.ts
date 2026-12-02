// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Everyday words for IFC classes ("Wände" for IfcWall), shared with Python
// (src/ifcwizard/words.json; Select Elements understands them too).
import data from "../../src/ifcwizard/words.json";
import type { Language } from "./i18n";

const CLASSES = data.classes as Record<string, Record<Language, string[]>>;

/** The everyday name of an IFC class ("IfcWall" -> "Wände"), or null if unknown. */
export function classWord(ifcClass: string, lang: Language): string | null {
  return CLASSES[ifcClass]?.[lang]?.[0] ?? null;
}

/** A value as people say it: a single known IFC class becomes its word. */
export function friendlyValue(text: string, lang: Language): string {
  return classWord(text.trim(), lang) ?? text;
}
