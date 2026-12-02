// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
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
      label: "Eigenschaft lesen",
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
      label: "Eigenschaft schreiben",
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
  "logic.if": {
    de: {
      label: "Wenn / Sonst",
      description:
        "Gibt 'dann', wenn die Bedingung wahr ist, sonst 'sonst'. Funktioniert pro Listeneintrag.",
    },
    fr: {
      label: "Si / Sinon",
      description:
        "Donne 'alors' si la condition est vraie, sinon 'sinon'. Fonctionne par élément de liste.",
    },
  },
  "logic.and": {
    de: { label: "Und", description: "Wahr, wenn a UND b wahr sind." },
    fr: { label: "Et", description: "Vrai si a ET b sont vrais." },
  },
  "logic.or": {
    de: { label: "Oder", description: "Wahr, wenn a ODER b (oder beide) wahr sind." },
    fr: { label: "Ou", description: "Vrai si a OU b (ou les deux) sont vrais." },
  },
  "logic.not": {
    de: { label: "Nicht", description: "Macht aus wahr falsch und aus falsch wahr." },
    fr: { label: "Non", description: "Transforme vrai en faux et faux en vrai." },
  },
  "logic.all_any": {
    de: {
      label: "Alle / Eines",
      description:
        "Prüft eine ganze Liste: sind ALLE wahr, MINDESTENS EINES, KEINES oder genau eines? Z.B. 'sind alle Wände aussen?'",
    },
    fr: {
      label: "Tous / Un",
      description: "Contrôle une liste entière : TOUS vrais, AU MOINS UN, AUCUN ou exactement un ?",
    },
  },
  "vec.vector": {
    de: {
      label: "Vektor XYZ",
      description: "Erstellt einen Vektor (oder Punkt) aus x, y und z in Metern.",
    },
    fr: {
      label: "Vecteur XYZ",
      description: "Crée un vecteur (ou point) à partir de x, y et z en mètres.",
    },
  },
  "vec.deconstruct": {
    de: {
      label: "Vektor zerlegen",
      description: "Zerlegt einen Vektor in x, y, z und gibt seine Länge.",
    },
    fr: {
      label: "Décomposer vecteur",
      description: "Décompose un vecteur en x, y, z et donne sa longueur.",
    },
  },
  "vec.math": {
    de: {
      label: "Vektor rechnen",
      description:
        "Addiert oder subtrahiert zwei Vektoren, oder bildet das Kreuzprodukt (ein Vektor rechtwinklig zu beiden).",
    },
    fr: {
      label: "Calcul vectoriel",
      description:
        "Additionne ou soustrait deux vecteurs, ou donne le produit vectoriel (perpendiculaire aux deux).",
    },
  },
  "vec.dot": {
    de: {
      label: "Skalarprodukt",
      description:
        "a · b. Mit Einheitsvektoren: 1 = gleiche Richtung, 0 = rechtwinklig, -1 = entgegengesetzt.",
    },
    fr: {
      label: "Produit scalaire",
      description:
        "a · b. Vecteurs unitaires : 1 = même direction, 0 = perpendiculaires, -1 = opposés.",
    },
  },
  "vec.scale": {
    de: {
      label: "Vektor skalieren",
      description: "Multipliziert einen Vektor mit einem Faktor (-1 dreht ihn um).",
    },
    fr: {
      label: "Mettre à l'échelle",
      description: "Multiplie un vecteur par un facteur (-1 l'inverse).",
    },
  },
  "vec.unit": {
    de: { label: "Einheitsvektor", description: "Gleiche Richtung mit Länge 1 (normalisiert)." },
    fr: { label: "Vecteur unitaire", description: "Même direction avec longueur 1 (normalisé)." },
  },
  "vec.angle": {
    de: {
      label: "Winkel zwischen Vektoren",
      description: "Winkel zwischen zwei Richtungen in Grad (0 bis 180).",
    },
    fr: {
      label: "Angle entre vecteurs",
      description: "Angle entre deux directions en degrés (0 à 180).",
    },
  },
  "vec.rotate": {
    de: {
      label: "Vektor drehen",
      description: "Dreht einen Vektor um eine Achse (Grad, gegen den Uhrzeigersinn).",
    },
    fr: {
      label: "Tourner vecteur",
      description: "Tourne un vecteur autour d'un axe (degrés, sens antihoraire).",
    },
  },
  "vec.distance": {
    de: { label: "Abstand", description: "Abstand zwischen zwei Punkten in Metern." },
    fr: { label: "Distance", description: "Distance entre deux points en mètres." },
  },
  "vec.normals": {
    de: {
      label: "Flächennormalen",
      description:
        "Richtungen, in die die Flächen einer Form zeigen (nach aussen, Länge 1), mit Fläche (m²) und Mittelpunkt. 'Zusammenfassen' gibt pro Richtung einen Eintrag, ein Quader also 6.",
    },
    fr: {
      label: "Normales des faces",
      description:
        "Directions des faces d'une forme (vers l'extérieur, longueur 1), avec aire (m²) et centre. 'Fusionner' donne une entrée par direction.",
    },
  },
  "vec.element_axes": {
    de: {
      label: "Element-Achsen",
      description:
        "Wo ein Element sitzt und wie es gedreht ist: Ursprung (Punkt, Meter) und lokale x- / y- / z-Richtung (z.B. entlang und quer zur Wand).",
    },
    fr: {
      label: "Axes de l'élément",
      description:
        "Où se trouve un élément et comment il est tourné : origine (point, mètres) et directions locales x / y / z.",
    },
  },
  "ifc.filter": {
    de: {
      label: "Elemente filtern",
      description:
        "Behält die Elemente, die eine Bedingung als Satz erfüllen, z.B. 'IsExternal = wahr und Volumen > 2 oder Name enthält Aussen'. Wörter: und, oder, nicht, enthält, beginnt mit, ist leer; Eigenschaften wie Name, Klasse, Geschoss, Material, Volumen, Höhe oder Pset_WallCommon.FireRating.",
    },
    fr: {
      label: "Filtrer éléments",
      description:
        "Garde les éléments qui remplissent une condition écrite comme une phrase, p.ex. 'IsExternal = vrai et Volume > 2 ou Name contient Ext'. Mots : et, ou, non, contient, commence par, est vide.",
    },
  },
  "data.map_values": {
    de: {
      label: "Zuordnen (Wenn → Dann)",
      description:
        "Schlägt einen Wert in einer Wenn → Dann-Tabelle nach, wie WENNS in Excel: z.B. EI30 → orange, EI60 → grün. 'Wenn' kann ein Wert sein, ein Vergleich ('> 100'), ein Muster ('EI*') oder '*' für alles andere. Die erste passende Zeile gilt.",
    },
    fr: {
      label: "Associer (Si → Alors)",
      description:
        "Cherche une valeur dans un tableau Si → Alors, comme SI.CONDITIONS dans Excel : p.ex. EI30 → orange. 'Si' peut être une valeur, une comparaison ('> 100'), un motif ('EI*') ou '*' pour le reste.",
    },
  },
  "view.color": {
    de: {
      label: "Färben",
      description:
        "Zeigt Elemente oder Formen im 3D in einer Farbe, z.B. 'rot', 'grün' oder '#ff9500'. Nur die Ansicht ändert sich, nicht das Modell.",
    },
    fr: {
      label: "Colorer",
      description:
        "Affiche des éléments ou des formes dans une couleur en 3D, p.ex. 'rouge' ou '#ff9500'. Seule la vue change, pas le modèle.",
    },
  },
  "view.color_by": {
    de: {
      label: "Färben nach Eigenschaft",
      description:
        "Färbt Elemente im 3D nach einer Eigenschaft, mit Legende: z.B. 'FireRating', 'Klasse', 'Geschoss', 'Volumen' oder 'Pset_WallCommon.IsExternal'. Texte und Ja/Nein bekommen je eine Farbe, Zahlen eine Skala von blau bis rot. Optional eine eigene Wenn → Dann-Farbtabelle.",
    },
    fr: {
      label: "Colorer par propriété",
      description:
        "Colore les éléments en 3D selon une propriété, avec légende : textes et oui/non une couleur chacun, nombres une échelle du bleu au rouge. Optionnel : votre tableau Si → Alors.",
    },
  },
  "ifc.by_global_id": {
    de: {
      label: "Elemente nach GlobalId",
      description:
        "Findet Elemente über ihre GlobalIds (durch Komma, Leerzeichen oder neue Zeile getrennt). Entsteht mit «Als Auswahl übernehmen» nach dem Auswählen im 3D.",
    },
    fr: {
      label: "Éléments par GlobalId",
      description:
        "Trouve des éléments par leurs GlobalIds (séparés par virgule, espace ou retour). Créé par 'Utiliser comme sélection' après un choix en 3D.",
    },
  },
  "data.table_to_model": {
    de: {
      label: "Tabelle ins Modell",
      description:
        "Schreibt die Spalten einer Tabelle (Excel, CSV, JSON) als Eigenschaften auf die Elemente: jede Zeile wird über ihre Schlüsselspalte zugeordnet (z.B. GlobalId, Name, Tag oder eine Eigenschaft). Eine Spalte 'Pset_X.Eigenschaft' kommt in dieses Set, die anderen in 'Pset'. Leere Zellen werden übersprungen; der Bericht zeigt, was geschrieben wurde.",
    },
    fr: {
      label: "Tableau vers modèle",
      description:
        "Écrit les colonnes d'un tableau (Excel, CSV, JSON) comme propriétés des éléments, associés par une colonne clé (GlobalId, Name, Tag ou une propriété). Les cellules vides sont ignorées.",
    },
  },
  "data.update_excel": {
    de: {
      label: "In bestehendes Excel schreiben",
      description:
        "Schreibt Werte in DEINE Excel- (oder CSV-)Datei: Zeilen mit gleichem Schlüssel (z.B. GlobalId) werden aktualisiert, fehlende Spalten ergänzt, neue Schlüssel angehängt. Formatierung, Formeln und andere Blätter bleiben erhalten. Gespeichert als neue Datei.",
    },
    fr: {
      label: "Mettre à jour un Excel",
      description:
        "Écrit des valeurs dans VOTRE fichier Excel (ou CSV) : lignes avec la même clé mises à jour, colonnes manquantes ajoutées. Mise en forme, formules et autres feuilles conservées. Enregistré comme nouveau fichier.",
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
  "ifc.name_storeys": {
    de: {
      label: "Geschosse benennen",
      description:
        "Benennt alle Geschosse einheitlich nach Höhe, z.B. 1.UG, EG, 1.OG, 2.OG. Das EG ist das Geschoss am nächsten bei 'Erdgeschoss-Höhe' (m). Oder eigene Namen eintippen (unterstes zuerst). 'Langnamen' schreibt z.B. 'Erdgeschoss' in LongName.",
    },
    fr: {
      label: "Nommer les étages",
      description:
        "Nomme tous les étages de façon uniforme selon la hauteur, p.ex. 1.UG, EG, 1.OG. Le rez est l'étage le plus proche de 'hauteur rez' (m). Ou saisir ses propres noms (le plus bas d'abord).",
    },
  },
  "ifc.sort_into_storeys": {
    de: {
      label: "In Geschosse einsortieren",
      description:
        "Ordnet jedes Bauteil dem Geschoss zu, in dem es steht: dem höchsten Geschoss, dessen Höhe auf oder unter dem Bauteil liegt. 'automatisch': Decken nach Oberkante (eine Decke gehört zum Geschoss darüber), alles andere nach Unterkante; oder 'Unterkante', 'Oberkante', 'Einfügepunkt'. Leer = alle Bauteile.",
    },
    fr: {
      label: "Ranger dans les étages",
      description:
        "Place chaque élément dans l'étage où il se trouve, selon sa hauteur (bas de la forme ou point d'insertion). Vide = tous les éléments.",
    },
  },
  "ifc.change_class": {
    de: {
      label: "IFC-Klasse ändern",
      description:
        "Macht aus Elementen eine andere IFC-Klasse, z.B. Proxys (IfcBuildingElementProxy) zu IfcWall. Name, Eigenschaften, Form, Geschoss und GlobalId bleiben.",
    },
    fr: {
      label: "Changer la classe IFC",
      description:
        "Change la classe IFC d'éléments, p.ex. des proxys en IfcWall. Nom, propriétés, forme, étage et GlobalId restent.",
    },
  },
  "ifc.classify_table": {
    de: {
      label: "Klassifizieren nach Tabelle",
      description:
        "Jede Zeile ist eine Regel: Abfrage | Code | Bezeichnung (optional System), z.B. 'IfcWall, Pset_WallCommon.IsExternal=TRUE' | C 2.1 | Aussenwand. Eintippen oder aus Excel einfügen.",
    },
    fr: {
      label: "Classer par tableau",
      description:
        "Chaque ligne est une règle : Requête | Code | Nom (option : Système). Saisir ou coller depuis Excel.",
    },
  },
  "ifc.split_layers": {
    de: {
      label: "In Schichten zerlegen",
      description:
        "Schichtenmodell: Jedes Bauteil mit Material-Schichtaufbau (Wände, Decken, Dächer) bekommt pro Schicht ein Teil mit Material und eigener Form, angehängt ans Bauteil. 'Form behalten' aus: Das Bauteil behält alle Daten, die Form zeigen die Teile (nichts doppelt). Leer = alle Bauteile mit Schichten.",
    },
    fr: {
      label: "Décomposer en couches",
      description:
        "Modèle de couches : chaque élément à couches de matériaux (murs, dalles, toits) reçoit une partie par couche, avec son matériau et sa forme. Vide = tous les éléments à couches.",
    },
  },
  "ifc.zones_from_spaces": {
    de: {
      label: "Zonen aus Räumen",
      description:
        "Zonenmodell aus dem Raummodell: Räume mit gleichem Wert in 'gruppieren nach' (z.B. 'Pset_SpaceCommon.Reference', 'LongName' oder eine eigene Eigenschaft wie die Wohnung) werden eine Zone: Gruppe (IfcZone), verschmolzener Zonenkörper (ab IFC4: IfcSpatialZone mit Zweck, z.B. Thermisch) sowie Fläche und Volumen. Leer = alle Räume.",
    },
    fr: {
      label: "Zones depuis espaces",
      description:
        "Modèle de zones : les espaces ayant la même valeur dans 'grouper par' deviennent une zone (IfcZone), avec un volume fusionné (IFC4+ : IfcSpatialZone), surface et volume. Vide = tous les espaces.",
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
  "ifc.base_quantities": {
    de: {
      label: "Basismengen berechnen",
      description:
        "Berechnet die Standard-Mengen nach IFC (Qto_WallBaseQuantities, Qto_SlabBaseQuantities, Qto_SpaceBaseQuantities …): Längen, Flächen, Volumen, brutto und netto (ohne Öffnungen), und schreibt sie ins Modell. Leer = alle Bauteile und Räume.",
    },
    fr: {
      label: "Générer quantités de base",
      description:
        "Calcule les quantités standard IFC (Qto_WallBaseQuantities, Qto_SlabBaseQuantities, Qto_SpaceBaseQuantities …) : longueurs, surfaces, volumes, brut et net (sans ouvertures), et les écrit dans le modèle. Vide = tous les éléments et espaces.",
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
  spaces: { de: "Räume", fr: "espaces" },
  group_by: { de: "gruppieren nach", fr: "grouper par" },
  purpose: { de: "Zweck", fr: "usage" },
  melt: { de: "verschmelzen", fr: "fusionner" },
  zones: { de: "Zonen", fr: "zones" },
  volumes: { de: "Zonenkörper", fr: "volumes" },
  parts: { de: "Teile", fr: "parties" },
  skipped: { de: "übersprungen", fr: "ignorés" },
  keep_shape: { de: "Form behalten", fr: "garder la forme" },
  scheme: { de: "Schema", fr: "schéma" },
  ground: { de: "Erdgeschoss-Höhe", fr: "hauteur rez" },
  long_names: { de: "Langnamen", fr: "noms longs" },
  old_names: { de: "alte Namen", fr: "anciens noms" },
  new_names: { de: "neue Namen", fr: "nouveaux noms" },
  moved: { de: "verschoben", fr: "déplacés" },
  tolerance: { de: "Toleranz", fr: "tolérance" },
  output: { de: "neue Datei", fr: "nouveau fichier" },
  add_missing: { de: "fehlende anhängen", fr: "ajouter manquants" },
  updated: { de: "aktualisiert", fr: "mis à jour" },
  added: { de: "angehängt", fr: "ajoutés" },
  pset: { de: "Pset", fr: "pset" },
  global_ids: { de: "GlobalIds", fr: "GlobalIds" },
  missing: { de: "fehlend", fr: "manquants" },
  items: { de: "Elemente/Formen", fr: "éléments/formes" },
  color: { de: "Farbe", fr: "couleur" },
  label: { de: "Legende", fr: "légende" },
  coloring: { de: "Färbung", fr: "coloration" },
  legend: { de: "Legende", fr: "légende" },
  colors: { de: "eigene Farben", fr: "couleurs" },
  property: { de: "Eigenschaft", fr: "propriété" },
  table: { de: "Tabelle", fr: "tableau" },
  otherwise: { de: "sonst", fr: "sinon" },
  rest: { de: "Rest", fr: "reste" },
  condition: { de: "Bedingung", fr: "condition" },
  then: { de: "dann", fr: "alors" },
  else: { de: "sonst", fr: "sinon" },
  a: { de: "a", fr: "a" },
  b: { de: "b", fr: "b" },
  mode: { de: "Modus", fr: "mode" },
  true_count: { de: "Anzahl wahr", fr: "nombre vrai" },
  vector: { de: "Vektor", fr: "vecteur" },
  factor: { de: "Faktor", fr: "facteur" },
  degrees: { de: "Grad", fr: "degrés" },
  axis: { de: "Achse", fr: "axe" },
  distance: { de: "Abstand", fr: "distance" },
  normals: { de: "Normalen", fr: "normales" },
  areas: { de: "Flächen", fr: "aires" },
  centers: { de: "Mittelpunkte", fr: "centres" },
  merge: { de: "zusammenfassen", fr: "fusionner" },
  origin: { de: "Ursprung", fr: "origine" },
  x_axis: { de: "x-Achse", fr: "axe x" },
  y_axis: { de: "y-Achse", fr: "axe y" },
  z_axis: { de: "z-Achse", fr: "axe z" },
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

/** Translated choices of dropdowns (the saved value stays English). */
const OPTIONS: Record<string, Partial<Record<Language, string>>> = {
  auto: { de: "automatisch", fr: "automatique" },
  bottom: { de: "Unterkante", fr: "bas" },
  top: { de: "Oberkante", fr: "haut" },
  placement: { de: "Einfügepunkt", fr: "point d'insertion" },
  OCCUPANCY: { de: "Nutzung", fr: "occupation" },
  THERMAL: { de: "Thermisch (Energie)", fr: "thermique" },
  FIRESAFETY: { de: "Brandschutz", fr: "sécurité incendie" },
  VENTILATION: { de: "Lüftung", fr: "ventilation" },
  LIGHTING: { de: "Beleuchtung", fr: "éclairage" },
  SECURITY: { de: "Sicherheit", fr: "sécurité" },
  CONSTRUCTION: { de: "Bauabschnitt", fr: "construction" },
  TRANSPORT: { de: "Verkehr", fr: "circulation" },
  USERDEFINED: { de: "Andere", fr: "autre" },
  all: { de: "alle", fr: "tous" },
  any: { de: "mindestens eines", fr: "au moins un" },
  none: { de: "keines", fr: "aucun" },
  "exactly one": { de: "genau eines", fr: "exactement un" },
};

export function optionLabel(value: string, lang: Language): string {
  return OPTIONS[value]?.[lang] ?? value;
}

export function nodeLabel(spec: NodeSpec, lang: Language): string {
  return NODES[spec.type_id]?.[lang]?.label ?? spec.label;
}

export function nodeDescription(spec: NodeSpec, lang: Language): string {
  return NODES[spec.type_id]?.[lang]?.description ?? spec.description;
}

export function portLabel(name: string, lang: Language): string {
  return PORTS[name]?.[lang] ?? name;
}
