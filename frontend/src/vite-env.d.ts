// Type definitions for Vite features such as import.meta.env
/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "off" = this build never runs Python Script nodes (e.g. for bimvibe). */
  readonly VITE_IFCFLOW_SCRIPTS?: "on" | "off";
}
