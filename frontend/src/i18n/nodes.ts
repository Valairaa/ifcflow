// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Translated names and descriptions of the built-in nodes and their ports.
// Only the DISPLAY changes: saved graphs always use the English ids, so a
// graph made in German opens fine in French.
//
// Nodes without an entry (e.g. the generated IfcOpenShell nodes) show their
// English name from Python.
import type { NodeSpec } from "../types";
import type { Language } from "./index";

type Text = { label: string; description: string };
type NodeTexts = Record<string, Partial<Record<Language, Text>>>;

const NODES: NodeTexts = {
  "ifc.load": {
    de: { label: "IFC laden", description: "Öffnet ein IFC-Modell. Datei mit 📂 wählen." },
    fr: { label: "Charger IFC", description: "Ouvre un modèle IFC. Choisir le fichier avec 📂." },
  },
  "ifc.new": {
    de: { label: "Neues IFC", description: "Erstellt ein leeres Modell im gewählten Schema." },
    fr: { label: "Nouvel IFC", description: "Crée un modèle vide dans le schéma choisi." },
  },
  "ifc.save": {
    de: {
      label: "IFC speichern",
      description: "Schreibt das Modell als .ifc-Datei (Dateiliste rechts).",
    },
    fr: {
      label: "Enregistrer IFC",
      description: "Écrit le modèle en fichier .ifc (liste à droite).",
    },
  },
  "ifc.select": {
    de: {
      label: "Elemente auswählen",
      description:
        "Findet Elemente, z.B. 'IfcWall' oder 'IfcWall, Pset_WallCommon.IsExternal=TRUE'.",
    },
    fr: {
      label: "Sélectionner",
      description:
        "Trouve des éléments, p.ex. 'IfcWall' ou 'IfcWall, Pset_WallCommon.IsExternal=TRUE'.",
    },
  },
  "ifc.element_info": {
    de: {
      label: "Element-Info",
      description: "GlobalId, IFC-Klasse, Name und Typ eines Elements.",
    },
    fr: { label: "Infos élément", description: "GlobalId, classe IFC, nom et type d'un élément." },
  },
  "ifc.global_ids": {
    de: { label: "GlobalIds", description: "Die GlobalId jedes Elements." },
    fr: { label: "GlobalIds", description: "Le GlobalId de chaque élément." },
  },
  "ifc.get_property": {
    de: {
      label: "Property lesen",
      description: "Liest einen Wert aus einem Pset (auch vom Typ geerbt).",
    },
    fr: {
      label: "Lire propriété",
      description: "Lit une valeur d'un Pset (aussi héritée du type).",
    },
  },
  "ifc.get_psets": {
    de: { label: "Alle Psets", description: "Alle Property- und Mengen-Sets eines Elements." },
    fr: {
      label: "Tous les Psets",
      description: "Tous les jeux de propriétés et quantités d'un élément.",
    },
  },
  "ifc.set_property": {
    de: {
      label: "Property schreiben",
      description:
        "Schreibt einen Wert in ein Pset (wird bei Bedarf erstellt). Leere Werte werden übersprungen.",
    },
    fr: {
      label: "Écrire propriété",
      description:
        "Écrit une valeur dans un Pset (créé si besoin). Les valeurs vides sont ignorées.",
    },
  },
  "data.read_table": {
    de: {
      label: "Tabelle lesen",
      description: "Liest Excel, CSV oder JSON. Erste Zeile = Spaltennamen.",
    },
    fr: {
      label: "Lire tableau",
      description: "Lit Excel, CSV ou JSON. Première ligne = en-têtes.",
    },
  },
  "check.clash": {
    de: {
      label: "Kollisionsprüfung",
      description:
        "Findet Elemente aus Gruppe A, die Elemente aus Gruppe B schneiden (z.B. Leitungen durch Wände). Mindestabstand in m meldet auch zu nahe Elemente.",
    },
    fr: {
      label: "Détection de conflits",
      description:
        "Trouve les éléments du groupe A qui coupent ceux du groupe B (p.ex. conduites à travers les murs). La distance minimale (m) signale aussi les éléments trop proches.",
    },
  },
  "data.table": {
    de: {
      label: "Tabelle",
      description:
        "Eine Tabelle direkt im Graph. In Excel Zellen kopieren und mit Ctrl+V einfügen.",
    },
    fr: {
      label: "Tableau",
      description:
        "Un tableau dans le graphe. Copier des cellules dans Excel et coller avec Ctrl+V.",
    },
  },
  "data.apply_rules": {
    de: {
      label: "Regeln anwenden",
      description:
        "Jede Zeile ist eine Regel: Abfrage | Pset | Eigenschaft | Wert. Wenn Elemente zur Abfrage passen, wird der Wert geschrieben (Pset wird bei Bedarf erstellt).",
    },
    fr: {
      label: "Appliquer règles",
      description:
        "Chaque ligne est une règle : Requête | Pset | Propriété | Valeur. Les éléments trouvés reçoivent la valeur (le Pset est créé si besoin).",
    },
  },
  "data.read_json": {
    de: { label: "JSON lesen", description: "Liest eine beliebige JSON-Datei." },
    fr: { label: "Lire JSON", description: "Lit un fichier JSON quelconque." },
  },
  "data.list_files": {
    de: { label: "Dateien", description: "Dateinamen im Arbeitsbereich, z.B. Muster '*.pdf'." },
    fr: {
      label: "Fichiers",
      description: "Noms de fichiers de l'espace de travail, p.ex. '*.pdf'.",
    },
  },
  "data.column": {
    de: { label: "Spalte", description: "Alle Werte einer Tabellenspalte." },
    fr: { label: "Colonne", description: "Toutes les valeurs d'une colonne." },
  },
  "data.elements_to_table": {
    de: {
      label: "Elemente → Tabelle",
      description: "Eine Zeile pro Element, mit gewünschten Properties.",
    },
    fr: {
      label: "Éléments → tableau",
      description: "Une ligne par élément, avec les propriétés voulues.",
    },
  },
  "data.match_table": {
    de: {
      label: "Tabelle zuordnen",
      description:
        "Verbindet Tabellenzeilen (z.B. aus Excel) mit Elementen über GlobalId, Name oder Property.",
    },
    fr: {
      label: "Associer tableau",
      description: "Relie des lignes (p.ex. Excel) aux éléments par GlobalId, nom ou propriété.",
    },
  },
  "data.write_table": {
    de: {
      label: "Tabelle exportieren",
      description: "Speichert als Excel, CSV oder JSON (je nach Endung).",
    },
    fr: {
      label: "Exporter tableau",
      description: "Enregistre en Excel, CSV ou JSON (selon l'extension).",
    },
  },
  "data.write_json": {
    de: { label: "JSON exportieren", description: "Speichert beliebige Daten als JSON." },
    fr: { label: "Exporter JSON", description: "Enregistre des données en JSON." },
  },
  "data.link_document": {
    de: {
      label: "Dokument verknüpfen",
      description: "Verknüpft ein Dokument (PDF, Plan …) mit Elementen.",
    },
    fr: { label: "Lier document", description: "Lie un document (PDF, plan …) aux éléments." },
  },
  "params.number": {
    de: { label: "Zahl (Slider)", description: "Eine Zahl, mit dem Schieberegler einstellbar." },
    fr: { label: "Nombre (curseur)", description: "Un nombre réglable avec le curseur." },
  },
  "params.text": {
    de: { label: "Text", description: "Ein Text, z.B. eine Abfrage oder ein Property-Name." },
    fr: { label: "Texte", description: "Un texte, p.ex. une requête ou un nom de propriété." },
  },
  "params.boolean": {
    de: { label: "Schalter", description: "Wahr / Falsch." },
    fr: { label: "Interrupteur", description: "Vrai / Faux." },
  },
  "params.panel": {
    de: { label: "Anzeige", description: "Zeigt an, was angeschlossen ist." },
    fr: { label: "Panneau", description: "Affiche ce qui est connecté." },
  },
  "math.operation": {
    de: { label: "Rechnen", description: "a + b, a − b, a × b, a ÷ b oder a ^ b." },
    fr: { label: "Calcul", description: "a + b, a − b, a × b, a ÷ b ou a ^ b." },
  },
  "math.compare": {
    de: { label: "Vergleichen", description: "Vergleicht a und b und gibt Wahr/Falsch zurück." },
    fr: { label: "Comparer", description: "Compare a et b, renvoie vrai/faux." },
  },
  "list.length": {
    de: { label: "Anzahl", description: "Wie viele Einträge eine Liste hat." },
    fr: { label: "Longueur", description: "Nombre d'éléments d'une liste." },
  },
  "list.item": {
    de: {
      label: "Listeneintrag",
      description: "Der Eintrag an einer Position (negativ = von hinten).",
    },
    fr: {
      label: "Élément de liste",
      description: "L'élément à une position (négatif = depuis la fin).",
    },
  },
  "list.flatten": {
    de: { label: "Flatten", description: "Macht aus verschachtelten Listen eine flache Liste." },
    fr: { label: "Aplatir", description: "Transforme des listes imbriquées en une liste plate." },
  },
  "list.graft": {
    de: { label: "Graft", description: "Steckt jeden Eintrag in eine eigene Liste." },
    fr: { label: "Greffer", description: "Met chaque élément dans sa propre liste." },
  },
  "list.filter": {
    de: { label: "Filtern", description: "Behält die Einträge, deren Maske Wahr ist." },
    fr: { label: "Filtrer", description: "Garde les éléments dont le masque est vrai." },
  },
  "script.python": {
    de: {
      label: "Python-Script",
      description: "Eigener Python-Code. Eingänge x, y, file; Ergebnis in `result`.",
    },
    fr: {
      label: "Script Python",
      description: "Code Python libre. Entrées x, y, file ; résultat dans `result`.",
    },
  },
  "ifc.create_element": {
    de: {
      label: "Element erstellen",
      description:
        "Erstellt ein neues IFC-Element mit Name, Form, Geschoss und Psets. Ohne Geschoss kommt es ins erste Geschoss.",
    },
    fr: {
      label: "Créer élément",
      description:
        "Crée un nouvel élément IFC avec nom, forme, étage et Psets. Sans étage, il va dans le premier étage.",
    },
  },
  "ifc.deconstruct": {
    de: {
      label: "Element zerlegen",
      description:
        "Zerlegt ein Element in seine Infos: Klasse, Name, Typ, Geschoss, Psets, Materialien, Position (m).",
    },
    fr: {
      label: "Décomposer élément",
      description:
        "Décompose un élément : classe, nom, type, étage, Psets, matériaux, position (m).",
    },
  },
  "ifc.remove_elements": {
    de: {
      label: "Elemente löschen",
      description:
        "Löscht Elemente samt Form und Beziehungen aus dem Modell (z.B. die Originale nach dem Verschmelzen).",
    },
    fr: {
      label: "Supprimer éléments",
      description:
        "Supprime des éléments du modèle avec leur forme et leurs relations (p.ex. les originaux après fusion).",
    },
  },
  "patch.move_rotate": {
    de: {
      label: "Modell verschieben & drehen",
      description:
        "Verschiebt das ganze Modell um x / y / z (Meter) und dreht es im Grundriss um den Ursprung (Grad, gegen den Uhrzeigersinn).",
    },
    fr: {
      label: "Déplacer & tourner le modèle",
      description:
        "Déplace tout le modèle de x / y / z (mètres) et le tourne en plan autour de l'origine (degrés, sens antihoraire).",
    },
  },
  "patch.merge": {
    de: {
      label: "Modelle zusammenführen",
      description:
        "Kopiert die anderen Modelle ins erste (z.B. Architektur + Haustechnik). Längen werden umgerechnet; Gebäude und Geschosse werden nicht zusammengelegt.",
    },
    fr: {
      label: "Fusionner des modèles",
      description:
        "Copie les autres modèles dans le premier (p.ex. architecture + CVC). Les longueurs sont converties; bâtiments et étages ne sont pas regroupés.",
    },
  },
  "patch.extract": {
    de: {
      label: "In neues Modell extrahieren",
      description:
        "Erstellt ein neues Modell nur mit den Elementen der Abfrage (z.B. 'IfcWall, IfcSlab'), samt Geschossen, Typen und Eigenschaften.",
    },
    fr: {
      label: "Extraire dans un nouveau modèle",
      description:
        "Crée un nouveau modèle avec seulement les éléments de la requête (p.ex. 'IfcWall, IfcSlab'), avec étages, types et propriétés.",
    },
  },
  "patch.convert_unit": {
    de: {
      label: "Längeneinheit umrechnen",
      description: "Schreibt alle Längen des Modells in eine andere Einheit um (z.B. Millimeter).",
    },
    fr: {
      label: "Convertir l'unité de longueur",
      description:
        "Réécrit toutes les longueurs du modèle dans une autre unité (p.ex. millimètres).",
    },
  },
  "patch.new_global_ids": {
    de: {
      label: "Neue GlobalIds",
      description:
        "Vergibt neue GlobalIds, z.B. nach dem Kopieren eines Modells. 'Nur Duplikate' behält alle bereits eindeutigen IDs.",
    },
    fr: {
      label: "Nouveaux GlobalIds",
      description:
        "Attribue de nouveaux GlobalIds, p.ex. après copie d'un modèle. 'Seulement doublons' garde les IDs déjà uniques.",
    },
  },
  "patch.change_schema": {
    de: {
      label: "IFC-Schema ändern",
      description:
        "Wandelt das Modell in eine andere IFC-Version um (experimentell). IFC2X3 → IFC4 klappt am besten; Informationen können verloren gehen, Ergebnis prüfen.",
    },
    fr: {
      label: "Changer le schéma IFC",
      description:
        "Convertit le modèle vers une autre version IFC (expérimental). IFC2X3 → IFC4 marche le mieux; des informations peuvent se perdre.",
    },
  },
  "geom.from_element": {
    de: {
      label: "Element-Geometrie",
      description: "Die 3D-Form eines Elements (Öffnungen abgezogen), in Metern.",
    },
    fr: {
      label: "Géométrie d'élément",
      description: "La forme 3D d'un élément (ouvertures déduites), en mètres.",
    },
  },
  "geom.box": {
    de: {
      label: "Quader",
      description: "Ein Quader ab der unteren Ecke (x, y, z) mit Länge, Breite, Höhe in Metern.",
    },
    fr: {
      label: "Boîte",
      description:
        "Une boîte depuis le coin inférieur (x, y, z) avec longueur, largeur, hauteur en mètres.",
    },
  },
  "geom.boolean": {
    de: {
      label: "Boolean",
      description:
        "union: A und B verschmelzen. difference: A minus B (z.B. Aussparung). intersection: nur die Überlappung.",
    },
    fr: {
      label: "Booléen",
      description:
        "union : fusionner A et B. difference : A moins B (p.ex. réservation). intersection : seulement le recouvrement.",
    },
  },
  "geom.move": {
    de: { label: "Verschieben", description: "Verschiebt eine Form um dx, dy, dz Meter." },
    fr: { label: "Déplacer", description: "Déplace une forme de dx, dy, dz mètres." },
  },
  "geom.info": {
    de: {
      label: "Geometrie-Info",
      description: "Volumen (m³), Oberfläche (m²), Begrenzungsbox und Mittelpunkt (m).",
    },
    fr: {
      label: "Infos géométrie",
      description: "Volume (m³), surface (m²), boîte englobante et centre (m).",
    },
  },
  "ifc.get_attribute": {
    de: {
      label: "Attribut lesen",
      description: "Liest ein IFC-Attribut, z.B. Name, Description, ObjectType, Tag.",
    },
    fr: {
      label: "Lire attribut",
      description: "Lit un attribut IFC, p.ex. Name, Description, ObjectType, Tag.",
    },
  },
  "ifc.set_attribute": {
    de: {
      label: "Attribut schreiben",
      description:
        "Schreibt ein IFC-Attribut (Name, Description, Tag …) auf alle Elemente. Leere Werte werden übersprungen.",
    },
    fr: {
      label: "Écrire attribut",
      description:
        "Écrit un attribut IFC (Name, Description, Tag …) sur tous les éléments. Les valeurs vides sont ignorées.",
    },
  },
  "ifc.create_project": {
    de: {
      label: "Projekt anlegen",
      description:
        "Richtet ein leeres Modell ein: Projekt, Einheiten, Grundstück, Gebäude, Geschosse (z.B. 'EG, OG1') mit Höhen in m.",
    },
    fr: {
      label: "Créer projet",
      description:
        "Prépare un modèle vide : projet, unités, terrain, bâtiment, étages (p.ex. 'RDC, 1er') avec altitudes en m.",
    },
  },
  "ifc.storeys": {
    de: {
      label: "Geschosse",
      description: "Alle Geschosse des Modells, von unten nach oben, mit Namen und Höhen (m).",
    },
    fr: {
      label: "Étages",
      description: "Tous les étages du modèle, de bas en haut, avec noms et altitudes (m).",
    },
  },
  "ifc.contents": {
    de: {
      label: "Elemente im Geschoss",
      description: "Alle Elemente in einem Geschoss, Raum oder Gebäude.",
    },
    fr: {
      label: "Éléments de l'étage",
      description: "Tous les éléments d'un étage, d'un espace ou d'un bâtiment.",
    },
  },
  "ifc.assign_container": {
    de: {
      label: "Ins Geschoss verschieben",
      description: "Ordnet Elemente einem Geschoss oder Raum zu (und nimmt sie aus dem alten).",
    },
    fr: {
      label: "Déplacer vers étage",
      description: "Attribue des éléments à un étage ou espace (et les retire de l'ancien).",
    },
  },
  "ifc.create_type": {
    de: {
      label: "Typ erstellen",
      description: "Erstellt einen Elementtyp, z.B. IfcWallType 'Beton 30 cm'.",
    },
    fr: {
      label: "Créer type",
      description: "Crée un type d'élément, p.ex. IfcWallType 'Béton 30 cm'.",
    },
  },
  "ifc.assign_type": {
    de: {
      label: "Typ zuweisen",
      description: "Gibt Elementen einen Typ. Dessen Eigenschaften werden vererbt.",
    },
    fr: {
      label: "Attribuer type",
      description: "Donne un type aux éléments. Ses propriétés sont héritées.",
    },
  },
  "ifc.assign_material": {
    de: {
      label: "Material zuweisen",
      description:
        "Weist ein Material per Name zu, z.B. 'Beton C30/37'. Fehlt es, wird es erstellt; ein altes Material wird ersetzt.",
    },
    fr: {
      label: "Attribuer matériau",
      description:
        "Attribue un matériau par nom, p.ex. 'Béton C30/37'. Créé s'il manque ; l'ancien est remplacé.",
    },
  },
  "ifc.add_classification": {
    de: {
      label: "Klassifizieren",
      description:
        "Fügt einen Code hinzu, z.B. System 'eBKP-H', Code 'C 2.1'. Codes auch als Liste (z.B. aus Excel).",
    },
    fr: {
      label: "Classifier",
      description:
        "Ajoute un code, p.ex. système 'eBKP-H', code 'C 2.1'. Codes aussi en liste (p.ex. d'Excel).",
    },
  },
  "ifc.get_classification": {
    de: {
      label: "Klassifikation lesen",
      description: "Die Klassifikations-Codes eines Elements (auch vom Typ geerbt).",
    },
    fr: {
      label: "Lire classification",
      description: "Les codes de classification d'un élément (aussi hérités du type).",
    },
  },
  "ifc.set_psets": {
    de: {
      label: "Psets schreiben",
      description:
        "Schreibt ganze Psets, z.B. 'psets' von Element zerlegen (Eigenschaften kopieren) oder 'Mengen' von Mengen berechnen.",
    },
    fr: {
      label: "Écrire Psets",
      description:
        "Écrit des Psets entiers, p.ex. les 'psets' de Décomposer élément (copier) ou les 'quantités' de Calculer quantités.",
    },
  },
  "ifc.quantities": {
    de: {
      label: "Mengen berechnen",
      description:
        "Volumen (m³), Oberfläche, Grundfläche, Seitenfläche (m²), Länge, Breite, Höhe (m) aus der Form.",
    },
    fr: {
      label: "Calculer quantités",
      description:
        "Volume (m³), surface, emprise, surface latérale (m²), longueur, largeur, hauteur (m) depuis la forme.",
    },
  },
};

const PORTS: Record<string, Partial<Record<Language, string>>> = {
  x: { de: "x", fr: "x" },
  y: { de: "y", fr: "y" },
  z: { de: "z", fr: "z" },
  angle: { de: "Winkel", fr: "angle" },
  rotate_first: { de: "zuerst drehen", fr: "tourner d'abord" },
  others: { de: "weitere Modelle", fr: "autres modèles" },
  unit: { de: "Einheit", fr: "unité" },
  only_duplicates: { de: "nur Duplikate", fr: "seulement doublons" },
  schema: { de: "Schema", fr: "schéma" },
  file: { de: "Modell", fr: "modèle" },
  elements: { de: "Elemente", fr: "éléments" },
  element: { de: "Element", fr: "élément" },
  query: { de: "Abfrage", fr: "requête" },
  path: { de: "Datei", fr: "fichier" },
  value: { de: "Wert", fr: "valeur" },
  values: { de: "Werte", fr: "valeurs" },
  count: { de: "Anzahl", fr: "nombre" },
  rows: { de: "Zeilen", fr: "lignes" },
  columns: { de: "Spalten", fr: "colonnes" },
  column: { de: "Spalte", fr: "colonne" },
  list: { de: "Liste", fr: "liste" },
  item: { de: "Eintrag", fr: "élément" },
  tree: { de: "Baum", fr: "arbre" },
  mask: { de: "Maske", fr: "masque" },
  kept: { de: "behalten", fr: "gardés" },
  removed: { de: "entfernt", fr: "retirés" },
  data: { de: "Daten", fr: "données" },
  result: { de: "Ergebnis", fr: "résultat" },
  operation: { de: "Operation", fr: "opération" },
  comparison: { de: "Vergleich", fr: "comparaison" },
  minimum: { de: "Minimum", fr: "minimum" },
  maximum: { de: "Maximum", fr: "maximum" },
  ifc_class: { de: "IFC-Klasse", fr: "classe IFC" },
  type: { de: "Typ", fr: "type" },
  fields: { de: "Felder", fr: "champs" },
  matched: { de: "Treffer", fr: "trouvés" },
  found: { de: "gefunden", fr: "trouvé" },
  unmatched_rows: { de: "ohne Treffer", fr: "sans élément" },
  element_key: { de: "Element-Schlüssel", fr: "clé élément" },
  sheet: { de: "Blatt", fr: "feuille" },
  infer_types: { de: "Typen erkennen", fr: "détecter types" },
  location: { de: "Dokument", fr: "document" },
  identification: { de: "Nummer", fr: "numéro" },
  reference: { de: "Referenz", fr: "référence" },
  pattern: { de: "Muster", fr: "motif" },
  names: { de: "Namen", fr: "noms" },
  text: { de: "Text", fr: "texte" },
  rules: { de: "Regeln", fr: "règles" },
  group_a: { de: "Gruppe A", fr: "groupe A" },
  group_b: { de: "Gruppe B", fr: "groupe B" },
  clearance: { de: "Mindestabstand", fr: "distance min." },
  clashes: { de: "Kollisionen", fr: "conflits" },
  elements_a: { de: "Elemente A", fr: "éléments A" },
  elements_b: { de: "Elemente B", fr: "éléments B" },
  report: { de: "Protokoll", fr: "rapport" },
  geometry: { de: "Geometrie", fr: "géométrie" },
  volume: { de: "Volumen", fr: "volume" },
  area: { de: "Fläche", fr: "surface" },
  center: { de: "Mittelpunkt", fr: "centre" },
  length: { de: "Länge", fr: "longueur" },
  width: { de: "Breite", fr: "largeur" },
  height: { de: "Höhe", fr: "hauteur" },
  name: { de: "Name", fr: "nom" },
  description: { de: "Beschreibung", fr: "description" },
  object_type: { de: "Objekttyp", fr: "type d'objet" },
  tag: { de: "Kennung", fr: "repère" },
  predefined_type: { de: "Vordefinierter Typ", fr: "type prédéfini" },
  container: { de: "Geschoss", fr: "étage" },
  psets: { de: "Psets", fr: "Psets" },
  properties: { de: "Eigenschaften", fr: "propriétés" },
  materials: { de: "Materialien", fr: "matériaux" },
  global_id: { de: "GlobalId", fr: "GlobalId" },
  attribute: { de: "Attribut", fr: "attribut" },
  project: { de: "Projekt", fr: "projet" },
  site: { de: "Grundstück", fr: "terrain" },
  building: { de: "Gebäude", fr: "bâtiment" },
  storeys: { de: "Geschosse", fr: "étages" },
  elevations: { de: "Höhen", fr: "altitudes" },
  recursive: { de: "mit Unterebenen", fr: "récursif" },
  material: { de: "Material", fr: "matériau" },
  category: { de: "Kategorie", fr: "catégorie" },
  system: { de: "System", fr: "système" },
  code: { de: "Code", fr: "code" },
  codes: { de: "Codes", fr: "codes" },
  systems: { de: "Systeme", fr: "systèmes" },
  footprint: { de: "Grundfläche", fr: "emprise" },
  side_area: { de: "Seitenfläche", fr: "surface latérale" },
  quantities: { de: "Mengen", fr: "quantités" },
  source: { de: "Herausgeber", fr: "éditeur" },
  edition: { de: "Ausgabe", fr: "édition" },
};

export function nodeLabel(spec: NodeSpec, lang: Language): string {
  return NODES[spec.type_id]?.[lang]?.label ?? spec.label;
}

export function nodeDescription(spec: NodeSpec, lang: Language): string {
  return NODES[spec.type_id]?.[lang]?.description ?? spec.description;
}

export function portLabel(name: string, lang: Language): string {
  return PORTS[name]?.[lang] ?? name;
}
