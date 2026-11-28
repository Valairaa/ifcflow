// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Translations for the editor UI (German, English, French).
// To add a text: add the key to `en` first, then to `de` and `fr`.
// TypeScript reports an error if a language is missing a key.
// Node names come from Python and are English for now (see docs/ROADMAP.md).

const en = {
  files: "Files",
  upload: "Upload",
  download: "Download",
  remove: "Remove",
  dropHint: "Drop IFC, Excel, CSV, JSON, PDF … here. Files stay in this browser tab.",
  uploaded: "Added",
  run: "Run",
  autoRun: "Auto-run",
  save: "Save",
  open: "Open",
  undo: "Undo",
  redo: "Redo",
  help: "Help",
  searchPlaceholder: "Search nodes… (e.g. select, pset, wall)",
  noResults: "No matching node",
  backendDown: "The engine could not start",
  missingNodes: "Unknown node types were skipped:",
  running: "Running…",
  nodesLoaded: "nodes available",
  emptyHint: "Double-click the canvas to add a node",
  shortcuts:
    "Double-click: add node · Drag a wire into empty space: add a connected node · " +
    "Shift while connecting: add a wire (keep the old ones) · Delete: remove · " +
    "Ctrl+E: enable/disable · Ctrl+C/V: copy/paste · Ctrl+Z / Ctrl+Shift+Z: undo/redo · " +
    "Ctrl+S: save · F1: node help · Right or middle mouse: pan",
};

type Dictionary = typeof en;

const de: Dictionary = {
  files: "Dateien",
  upload: "Hochladen",
  download: "Herunterladen",
  remove: "Entfernen",
  dropHint: "IFC, Excel, CSV, JSON, PDF … hierher ziehen. Dateien bleiben in diesem Browser-Tab.",
  uploaded: "Hinzugefügt",
  run: "Ausführen",
  autoRun: "Automatisch",
  save: "Speichern",
  open: "Öffnen",
  undo: "Rückgängig",
  redo: "Wiederholen",
  help: "Hilfe",
  searchPlaceholder: "Nodes suchen… (z.B. select, pset, wall)",
  noResults: "Kein passender Node",
  backendDown: "Die Engine konnte nicht starten",
  missingNodes: "Unbekannte Node-Typen wurden übersprungen:",
  running: "Berechne…",
  nodesLoaded: "Nodes verfügbar",
  emptyHint: "Doppelklick auf die Fläche, um einen Node hinzuzufügen",
  shortcuts:
    "Doppelklick: Node hinzufügen · Kabel ins Leere ziehen: verbundenen Node hinzufügen · " +
    "Shift beim Verbinden: Kabel hinzufügen (alte bleiben) · Entf: löschen · " +
    "Ctrl+E: aktivieren/deaktivieren · Ctrl+C/V: kopieren/einfügen · " +
    "Ctrl+Z / Ctrl+Shift+Z: rückgängig/wiederholen · Ctrl+S: speichern · F1: Node-Hilfe · " +
    "Rechte oder mittlere Maustaste: verschieben",
};

const fr: Dictionary = {
  files: "Fichiers",
  upload: "Importer",
  download: "Télécharger",
  remove: "Supprimer",
  dropHint: "Déposez IFC, Excel, CSV, JSON, PDF … ici. Les fichiers restent dans cet onglet.",
  uploaded: "Ajouté",
  run: "Exécuter",
  autoRun: "Automatique",
  save: "Enregistrer",
  open: "Ouvrir",
  undo: "Annuler",
  redo: "Rétablir",
  help: "Aide",
  searchPlaceholder: "Rechercher des nœuds… (p.ex. select, pset, wall)",
  noResults: "Aucun nœud correspondant",
  backendDown: "Le moteur n'a pas pu démarrer",
  missingNodes: "Types de nœuds inconnus ignorés :",
  running: "Calcul…",
  nodesLoaded: "nœuds disponibles",
  emptyHint: "Double-cliquez sur le canevas pour ajouter un nœud",
  shortcuts:
    "Double-clic : ajouter un nœud · Tirer un fil dans le vide : ajouter un nœud connecté · " +
    "Maj en connectant : ajouter un fil (garder les anciens) · Suppr : supprimer · " +
    "Ctrl+E : activer/désactiver · Ctrl+C/V : copier/coller · " +
    "Ctrl+Z / Ctrl+Maj+Z : annuler/rétablir · Ctrl+S : enregistrer · F1 : aide du nœud · " +
    "Bouton droit ou milieu : déplacer",
};

export const languages = { de, en, fr };
export type Language = keyof typeof languages;
export type TranslationKey = keyof Dictionary;

/** Pick the browser language if we support it, otherwise English. */
export function detectLanguage(): Language {
  const saved = localStorage.getItem("ifcflow.lang");
  if (saved && saved in languages) return saved as Language;
  const browser = navigator.language.slice(0, 2);
  return browser in languages ? (browser as Language) : "en";
}
