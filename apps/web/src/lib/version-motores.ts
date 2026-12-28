/** Con qué versión de los motores se hizo un cálculo guardado (#1588): si el motor cambió después, se avisa. */
const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const VIGENCIA_MS = 5 * 60_000;

export type Versiones = Record<string, string>;

let recordado: { en: number; v: Versiones } | null = null;

/** Versión de cada grupo de motores, o null si la API no la da o no contesta en 4 s: nunca impide calcular ni leer lo guardado. */
export async function versionesMotores(): Promise<Versiones | null> {
  if (recordado && Date.now() - recordado.en < VIGENCIA_MS) return recordado.v;
  try {
    const res = await fetch(`${BASE}/health`, { signal: AbortSignal.timeout(4000) });
    const m: unknown = res.ok ? (await res.json()).motores : null;
    if (!m || typeof m !== "object") return null;
    recordado = { en: Date.now(), v: m as Versiones };
    return recordado.v;
  } catch {
    return null;
  }
}

const POR_MODULO: Record<string, string> = { zapata: "concreto", muro: "concreto", pilotes: "pilotes" };

/** Grupo de motores (apps/api/version_motores.py) con que calcula un módulo guardado en `tabla`. */
export const grupoMotor = (tabla: string, modulo: string): string =>
  (tabla === "geopot_proyectos" && POR_MODULO[modulo]) || tabla.replace(/_proyectos$/, "");

export type EstadoVersion = "al_dia" | "anterior" | "sin_registro";

/** null cuando no se sabe con qué calcula hoy el motor: entonces no se afirma nada. */
export function estadoVersion(guardada: unknown, actual: string | undefined): EstadoVersion | null {
  if (!actual) return null;
  if (typeof guardada !== "string" || !guardada) return "sin_registro";
  return guardada === actual ? "al_dia" : "anterior";
}
