// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Translations for the editor UI (German, English, French).
// To add a text: add the key to `en` first, then to `de` and `fr`.
// TypeScript reports an error if a language is missing a key.
// Node names come from Python and are English for now (see docs/ROADMAP.md).

const en = {
  welcomeTitle: "Welcome to IfcFlow: connect tools instead of writing code",
  step1: "Drag a tool from the bar above onto the canvas, e.g. 🏢 IFC → 📂 Load IFC.",
  step2: "On the node, click 📂 and choose your .ifc file (it stays on your computer).",
  step3:
    "Drag from an output (right ●) to an input (left ●) of the next tool, e.g. Select Elements. The result updates automatically.",
  examplesTitle: "Or start with an example",
  exExcelTitle: "IFC → Excel",
  exExcelText: "List all walls with their properties and export them as an Excel file.",
  exClashTitle: "Clash check",
  exClashText: "Find pipes that go through walls, with a clash list for Excel.",
  exRulesTitle: "Rules from a table",
  exRulesText: "Write property sets with if-then rules, no code needed.",
  exWallsTitle: "Create walls",
  exWallsText: "Make a new model, add walls and set properties.",
  exMergeTitle: "Melt walls into one",
  exMergeText: "Union of the external walls, keep their properties, remove the originals.",
  tablePasted: "Table pasted from the clipboard, rows",
  modeSimple: "Simple",
  modePro: "Professional",
  modeSimpleHint: "The basic tools, small nodes. Ideal to get started.",
  modeProHint: "All tools: Python scripts, lists/data trees and ~650 IfcOpenShell functions.",
  codeWarningTitle: "This graph contains {n} Python script(s) from another source.",
  codeWarningText:
    "Scripts can read your models and files in this browser and send them elsewhere. They are switched off. Only enable them if you trust the source.",
  scriptsOffTitle: "Python scripts are switched off on this site ({n} in this graph).",
  scriptsOffText:
    "They don't run here, the rest of the graph does. Open IfcFlow on your own computer to run scripts.",
  codeShow: "Show code",
  codeEnable: "I trust it: enable",
  tabIfc: "IFC",
  tabData: "Data",
  tabParams: "Params",
  tabMath: "Math",
  tabLists: "Lists",
  tabGeometry: "Geometry",
  tabScript: "Script",
  tabAdvanced: "Advanced",
  filterTools: "Filter tools…",
  newGraph: "New",
  shareLink: "Copy link",
  linkCopied: "Link copied. The graph is inside the link, nothing is stored on a server.",
  linkTooLong: "Link copied, but it is very long. For big graphs use 'Download graph'.",
  linkInAddressBar: "The share link is now in the address bar.",
  linkOpened: "Graph opened from the link",
  restored: "Your last session was restored",
  files: "Files",
  upload: "Upload",
  download: "Download",
  remove: "Remove",
  dropHint: "Drop IFC, Excel, CSV, JSON, PDF … here. Files stay in this browser tab.",
  uploaded: "Added",
  run: "Run",
  autoRun: "Auto-run",
  save: "Download graph",
  open: "Upload graph",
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
    "Ctrl+E: enable/disable · Ctrl+C/X/V: copy/cut/paste (also between tabs; Excel cells become a table) · Ctrl+Z / Ctrl+Shift+Z: undo/redo · " +
    "Ctrl+S: save · F1: node help · Right or middle mouse: pan",
};

type Dictionary = typeof en;

const de: Dictionary = {
  welcomeTitle: "Willkommen bei IfcFlow: Werkzeuge verbinden statt programmieren",
  step1: "Ziehe ein Werkzeug aus der Leiste oben auf die Fläche, z.B. 🏢 IFC → 📂 IFC laden.",
  step2: "Klicke am Node auf 📂 und wähle deine .ifc-Datei (sie bleibt auf deinem Computer).",
  step3:
    "Ziehe von einem Ausgang (rechts ●) zu einem Eingang (links ●) des nächsten Werkzeugs, z.B. Elemente auswählen. Das Ergebnis aktualisiert sich automatisch.",
  examplesTitle: "Oder starte mit einem Beispiel",
  exExcelTitle: "IFC → Excel",
  exExcelText: "Alle Wände mit ihren Eigenschaften auflisten und als Excel-Datei exportieren.",
  exClashTitle: "Kollisionsprüfung",
  exClashText: "Leitungen finden, die durch Wände gehen, mit Kollisionsliste für Excel.",
  exRulesTitle: "Regeln aus einer Tabelle",
  exRulesText: "Psets mit Wenn-dann-Regeln schreiben, ganz ohne Code.",
  exWallsTitle: "Wände erstellen",
  exWallsText: "Neues Modell anlegen, Wände hinzufügen und Eigenschaften setzen.",
  exMergeTitle: "Wände verschmelzen",
  exMergeText:
    "Aussenwände per Union zu einer Wand vereinen, Eigenschaften übernehmen, Originale löschen.",
  tablePasted: "Tabelle aus der Zwischenablage eingefügt, Zeilen",
  modeSimple: "Einfach",
  modePro: "Profi",
  modeSimpleHint: "Die Grundwerkzeuge, kompakte Nodes. Ideal für den Einstieg.",
  modeProHint:
    "Alle Werkzeuge: Python-Scripts, Listen/Datenbäume und ~650 IfcOpenShell-Funktionen.",
  codeWarningTitle: "Dieser Graph enthält {n} Python-Script(s) aus einer fremden Quelle.",
  codeWarningText:
    "Scripts können deine Modelle und Dateien in diesem Browser lesen und weitersenden. Sie sind ausgeschaltet. Nur aktivieren, wenn du der Quelle vertraust.",
  scriptsOffTitle: "Python-Scripts sind auf dieser Seite ausgeschaltet ({n} in diesem Graph).",
  scriptsOffText:
    "Sie laufen hier nicht, der Rest des Graphen schon. Öffne IfcFlow auf deinem eigenen Rechner, um Scripts auszuführen.",
  codeShow: "Code ansehen",
  codeEnable: "Ich vertraue: aktivieren",
  tabIfc: "IFC",
  tabData: "Daten",
  tabParams: "Parameter",
  tabMath: "Mathe",
  tabLists: "Listen",
  tabGeometry: "Geometrie",
  tabScript: "Script",
  tabAdvanced: "Erweitert",
  filterTools: "Werkzeuge filtern…",
  newGraph: "Neu",
  shareLink: "Link kopieren",
  linkCopied: "Link kopiert. Der Graph steckt im Link, nichts wird auf einem Server gespeichert.",
  linkTooLong: "Link kopiert, aber sehr lang. Für grosse Graphen 'Graph herunterladen' nutzen.",
  linkInAddressBar: "Der Teilen-Link steht jetzt in der Adresszeile.",
  linkOpened: "Graph aus dem Link geöffnet",
  restored: "Deine letzte Sitzung wurde wiederhergestellt",
  files: "Dateien",
  upload: "Hochladen",
  download: "Herunterladen",
  remove: "Entfernen",
  dropHint: "IFC, Excel, CSV, JSON, PDF … hierher ziehen. Dateien bleiben in diesem Browser-Tab.",
  uploaded: "Hinzugefügt",
  run: "Ausführen",
  autoRun: "Automatisch",
  save: "Graph herunterladen",
  open: "Graph hochladen",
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
    "Ctrl+E: aktivieren/deaktivieren · Ctrl+C/X/V: kopieren/ausschneiden/einfügen (auch zwischen Tabs; Excel-Zellen werden zur Tabelle) · " +
    "Ctrl+Z / Ctrl+Shift+Z: rückgängig/wiederholen · Ctrl+S: speichern · F1: Node-Hilfe · " +
    "Rechte oder mittlere Maustaste: verschieben",
};

const fr: Dictionary = {
  welcomeTitle: "Bienvenue dans IfcFlow : reliez des outils au lieu de coder",
  step1: "Glissez un outil de la barre du haut sur le canevas, p.ex. 🏢 IFC → 📂 Charger IFC.",
  step2:
    "Sur le nœud, cliquez 📂 et choisissez votre fichier .ifc (il reste sur votre ordinateur).",
  step3:
    "Tirez d'une sortie (● à droite) vers une entrée (● à gauche) de l'outil suivant, p.ex. Sélectionner. Le résultat se met à jour tout seul.",
  examplesTitle: "Ou commencez avec un exemple",
  exExcelTitle: "IFC → Excel",
  exExcelText: "Lister tous les murs avec leurs propriétés et les exporter en Excel.",
  exClashTitle: "Détection de conflits",
  exClashText: "Trouver les conduites qui traversent des murs, avec liste pour Excel.",
  exRulesTitle: "Règles depuis un tableau",
  exRulesText: "Écrire des Psets avec des règles si-alors, sans code.",
  exWallsTitle: "Créer des murs",
  exWallsText: "Créer un modèle, ajouter des murs et définir des propriétés.",
  exMergeTitle: "Fusionner des murs",
  exMergeText: "Union des murs extérieurs, garder leurs propriétés, supprimer les originaux.",
  tablePasted: "Tableau collé depuis le presse-papiers, lignes",
  modeSimple: "Simple",
  modePro: "Expert",
  modeSimpleHint: "Les outils de base, nœuds compacts. Idéal pour débuter.",
  modeProHint: "Tous les outils : scripts Python, listes/arbres et ~650 fonctions IfcOpenShell.",
  codeWarningTitle: "Ce graphe contient {n} script(s) Python d'une source externe.",
  codeWarningText:
    "Les scripts peuvent lire vos modèles et fichiers dans ce navigateur et les envoyer ailleurs. Ils sont désactivés. Activez-les seulement si vous faites confiance à la source.",
  scriptsOffTitle: "Les scripts Python sont désactivés sur ce site ({n} dans ce graphe).",
  scriptsOffText:
    "Ils ne s'exécutent pas ici, le reste du graphe oui. Ouvrez IfcFlow sur votre propre ordinateur pour exécuter des scripts.",
  codeShow: "Voir le code",
  codeEnable: "J'ai confiance : activer",
  tabIfc: "IFC",
  tabData: "Données",
  tabParams: "Paramètres",
  tabMath: "Maths",
  tabLists: "Listes",
  tabGeometry: "Géométrie",
  tabScript: "Script",
  tabAdvanced: "Avancé",
  filterTools: "Filtrer les outils…",
  newGraph: "Nouveau",
  shareLink: "Copier le lien",
  linkCopied: "Lien copié. Le graphe est dans le lien, rien n'est stocké sur un serveur.",
  linkTooLong: "Lien copié, mais très long. Pour les grands graphes, utilisez 'Télécharger'.",
  linkInAddressBar: "Le lien de partage est maintenant dans la barre d'adresse.",
  linkOpened: "Graphe ouvert depuis le lien",
  restored: "Votre dernière session a été restaurée",
  files: "Fichiers",
  upload: "Importer",
  download: "Télécharger",
  remove: "Supprimer",
  dropHint: "Déposez IFC, Excel, CSV, JSON, PDF … ici. Les fichiers restent dans cet onglet.",
  uploaded: "Ajouté",
  run: "Exécuter",
  autoRun: "Automatique",
  save: "Télécharger le graphe",
  open: "Importer un graphe",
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
    "Ctrl+E : activer/désactiver · Ctrl+C/X/V : copier/couper/coller (aussi entre onglets) · " +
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
