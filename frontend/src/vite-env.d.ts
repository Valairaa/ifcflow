// Type definitions for Vite features such as import.meta.env
/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "off" = this build never runs Python Script nodes (e.g. for bimvibe). */
  readonly VITE_IFCWIZARD_SCRIPTS?: "on" | "off";
  /** Link to the source code of exactly this build (AGPL §13), set by the Pages workflow. */
  readonly VITE_SOURCE_URL?: string;
  /** Self-hosting: where Pyodide and the IfcOpenShell wheel are loaded from. */
  readonly VITE_PYODIDE_URL?: string;
  readonly VITE_IFCOPENSHELL_WHEEL?: string;
}
