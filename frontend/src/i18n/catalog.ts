// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Names of the sections in the tool library: the Python categories of the
// hand-written nodes, and the topics/modules of the ~700 IfcOpenShell nodes.
// Text that is missing here is shown as it comes from Python.
import type { Language } from "./index";

type Names = Record<string, Partial<Record<Language, string>> & { en: string }>;

/** Python category of hand-written nodes -> section name. */
const CATEGORIES: Names = {
  "IFC / File": { en: "File", de: "Datei", fr: "Fichier" },
  "IFC / Model": { en: "Whole model", de: "Ganzes Modell", fr: "Modèle entier" },
  "IFC / Query": { en: "Find & read", de: "Finden & lesen", fr: "Trouver & lire" },
  "IFC / Elements": { en: "Elements", de: "Elemente", fr: "Éléments" },
  "IFC / Structure": { en: "Storeys & structure", de: "Geschosse & Struktur", fr: "Étages" },
  "IFC / Classify": { en: "Types & classes", de: "Typen & Klassen", fr: "Types & classes" },
  "IFC / Properties": { en: "Properties", de: "Eigenschaften", fr: "Propriétés" },
  "IFC / Check": { en: "Checks", de: "Prüfungen", fr: "Contrôles" },
  Geometry: { en: "Shapes", de: "Formen", fr: "Formes" },
  "Data / Import": { en: "Import", de: "Importieren", fr: "Importer" },
  "Data / Table": { en: "Tables", de: "Tabellen", fr: "Tableaux" },
  "Data / Export": { en: "Export", de: "Exportieren", fr: "Exporter" },
  "Data / Documents": { en: "Documents", de: "Dokumente", fr: "Documents" },
  Vector: { en: "Vectors", de: "Vektoren", fr: "Vecteurs" },
  Logic: { en: "Logic", de: "Logik", fr: "Logique" },
  View: { en: "Colours", de: "Farben", fr: "Couleurs" },
  Params: { en: "Inputs", de: "Eingaben", fr: "Entrées" },
  Math: { en: "Calculate", de: "Rechnen", fr: "Calculer" },
  Lists: { en: "Lists", de: "Listen", fr: "Listes" },
  Script: { en: "Python", de: "Python", fr: "Python" },
};

/** Topics that group IfcOpenShell's modules (api = edit, util = read). */
const DOMAINS: Names = {
  structure: { en: "Project & structure", de: "Projekt & Struktur", fr: "Projet & structure" },
  elements: { en: "Elements & types", de: "Elemente & Typen", fr: "Éléments & types" },
  geometry: { en: "Geometry & look", de: "Geometrie & Darstellung", fr: "Géométrie & aspect" },
  information: {
    en: "Materials & information",
    de: "Material & Informationen",
    fr: "Matériaux & informations",
  },
  planning: { en: "Time & cost", de: "Zeit & Kosten", fr: "Temps & coûts" },
  structural: { en: "Structural analysis", de: "Statik", fr: "Analyse structurelle" },
  infrastructure: { en: "Infrastructure", de: "Infrastruktur", fr: "Infrastructure" },
  patch: { en: "Whole model (IfcPatch)", de: "Ganzes Modell (IfcPatch)", fr: "Modèle (IfcPatch)" },
  other: { en: "Schema & more", de: "Schema & Weiteres", fr: "Schéma & plus" },
};

/** IfcOpenShell module -> readable name. */
const MODULES: Names = {
  aggregate: { en: "Aggregation", de: "Aggregation", fr: "Agrégation" },
  alignment: { en: "Alignments", de: "Achsen (Alignment)", fr: "Alignements" },
  attribute: { en: "Attributes", de: "Attribute", fr: "Attributs" },
  boundary: { en: "Space boundaries", de: "Raumbegrenzungen", fr: "Limites d'espace" },
  classification: { en: "Classification", de: "Klassifikation", fr: "Classification" },
  cogo: { en: "Surveying (COGO)", de: "Vermessung (COGO)", fr: "Topométrie (COGO)" },
  constraint: { en: "Constraints", de: "Bedingungen", fr: "Contraintes" },
  context: { en: "Contexts", de: "Kontexte", fr: "Contextes" },
  control: { en: "Controls", de: "Steuerung", fr: "Contrôles" },
  cost: { en: "Costs", de: "Kosten", fr: "Coûts" },
  date: { en: "Dates", de: "Datum", fr: "Dates" },
  document: { en: "Documents", de: "Dokumente", fr: "Documents" },
  drawing: { en: "Drawings", de: "Pläne", fr: "Dessins" },
  element: { en: "Elements", de: "Elemente", fr: "Éléments" },
  feature: { en: "Openings & features", de: "Öffnungen & Features", fr: "Ouvertures" },
  fm: { en: "Facility management", de: "Facility Management", fr: "Gestion technique" },
  geolocation: { en: "Geolocation", de: "Geolokalisierung", fr: "Géolocalisation" },
  geometry: { en: "Geometry", de: "Geometrie", fr: "Géométrie" },
  georeference: { en: "Georeference", de: "Georeferenzierung", fr: "Géoréférencement" },
  grid: { en: "Grids", de: "Raster", fr: "Grilles" },
  group: { en: "Groups", de: "Gruppen", fr: "Groupes" },
  layer: { en: "Layers", de: "Layer", fr: "Calques" },
  library: { en: "Libraries", de: "Bibliotheken", fr: "Bibliothèques" },
  material: { en: "Materials", de: "Materialien", fr: "Matériaux" },
  nest: { en: "Nesting", de: "Verschachtelung", fr: "Imbrication" },
  owner: { en: "Owner & history", de: "Besitzer & Historie", fr: "Propriétaire" },
  placement: { en: "Placement", de: "Platzierung", fr: "Placement" },
  profile: { en: "Profiles", de: "Profile", fr: "Profils" },
  project: { en: "Project", de: "Projekt", fr: "Projet" },
  pset: { en: "Property sets", de: "Property Sets", fr: "Jeux de propriétés" },
  pset_template: { en: "Pset templates", de: "Pset-Vorlagen", fr: "Modèles de pset" },
  representation: { en: "Representations", de: "Darstellungen", fr: "Représentations" },
  resource: { en: "Resources", de: "Ressourcen", fr: "Ressources" },
  root: { en: "Create & copy", de: "Erstellen & Kopieren", fr: "Créer & copier" },
  schema: { en: "Schema", de: "Schema", fr: "Schéma" },
  selector: { en: "Selectors", de: "Selektoren", fr: "Sélecteurs" },
  sequence: { en: "Schedule (4D)", de: "Terminplan (4D)", fr: "Planning (4D)" },
  shape: { en: "Shape analysis", de: "Formanalyse", fr: "Analyse de forme" },
  shape_builder: { en: "Shape builder", de: "Formen bauen", fr: "Construire des formes" },
  spatial: { en: "Spatial structure", de: "Räumliche Struktur", fr: "Structure spatiale" },
  structural: { en: "Structural", de: "Statik", fr: "Structure" },
  style: { en: "Styles & colours", de: "Stile & Farben", fr: "Styles & couleurs" },
  system: { en: "Systems", de: "Systeme", fr: "Systèmes" },
  type: { en: "Types", de: "Typen", fr: "Types" },
  unit: { en: "Units", de: "Einheiten", fr: "Unités" },
  recipes: { en: "Recipes", de: "Rezepte", fr: "Recettes" },
};

function pick(names: Names, key: string, lang: Language): string {
  const entry = names[key];
  return entry ? (entry[lang] ?? entry.en) : key;
}

export const categoryName = (category: string, lang: Language) => pick(CATEGORIES, category, lang);
export const domainName = (domain: string, lang: Language) => pick(DOMAINS, domain, lang);
export const moduleName = (module: string, lang: Language) => pick(MODULES, module, lang);
