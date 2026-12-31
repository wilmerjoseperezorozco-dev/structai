/**
 * Diseñador de edificios (#210): arma la solicitud de POST /orquestador/edificio-3d/diseno, y pasa la respuesta al modelo
 * que dibuja la escena 3D. No calcula nada de ingeniería: todas las cifras son del motor.
 */
import plantillas from "@/data/plantillas_edificio.json";
import { supabase } from "@/lib/supabase";
import { mensajeDeError } from "@/lib/error-api";
import { leerConSupuestos } from "@/lib/supuestos";
import type { Comprobacion, ModeloEdificio, Nivel } from "@/components/portada/edificio";

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

export const MAX_PISOS = 10;
export const MAX_VANOS = 6;
/** Va en la solicitud y en el dibujo: así la escena no muestra un recubrimiento distinto del calculado (#559). */
export const RECUBRIMIENTO_MM = 40;

export type Piso = { altura_m: number; columna_mm: number; viga_b_mm: number; viga_h_mm: number };
/** Lo que escribe el ingeniero. `pisos[0]` es el primero. */
export type Proyecto = {
  nombre: string;
  municipio: string;
  departamento: string;
  divipola: string | null;
  aa: number;
  av: number;
  capacidad: "DES" | "DMO" | "DMI";
  perfil_suelo: "A" | "B" | "C" | "D" | "E";
  grupo_uso: "I" | "II" | "III" | "IV";
  luces_x_m: number[];
  luces_y_m: number[];
  pisos: Piso[];
  carga_muerta_kpa: number;
  carga_viva_kpa: number;
  fc_mpa: number;
  /** Velocidad básica del viento (Fig. B.6.4-1), m/s; null = no se evalúa. */
  viento_m_s: number | null;
  /** Cómo lleva la losa la carga a las vigas (#1588). Sin definir, el motor la supone en dos direcciones y lo advierte. */
  losa?: Losa | null;
};
export const LOSAS = { dos_direcciones: "Maciza, en dos direcciones", una_x: "Viguetas paralelas a X", una_y: "Viguetas paralelas a Y" } as const;
export type Losa = keyof typeof LOSAS;

/** Puntos de partida que cumplen: test_plantillas_edificio_210.py (orquestador) los pasa por el motor. */
export const PLANTILLAS = plantillas as { id: string; nombre: string; proyecto: Proyecto }[];

// ── Respuesta (solo los campos que se usan) ─────────────────────────────────────────────────────────────────────
type Verif = { nombre: string; demanda: number | null; capacidad: number | null; unidad: string; cumple: boolean; norma: string };
type ColumnaApi = {
  piso: number; c: number; c_y: number | null; n: number; biaxial: number | null;
  diseno: { n_barras: number; n_por_cara: number; barra: string; estribo: string; s_confinamiento_mm: number; s_fuera_mm: number; lo_mm: number; verificaciones: Verif[] } | null;
};
type VigaApi = {
  nivel: number; b: number; h: number; n: number;
  diseno: { barra: string; n_superior: number; n_inferior: number; estribo: string; s_confinamiento_mm: number; s_centro_mm: number; verificaciones: Verif[] } | null;
};
export type LineaMemoria = { concepto: string; valor: unknown; unidad: string; referencia: string; estado: string; ecuacion: string };
export type Memoria = {
  generado: string; motor: string; aviso: string; proyecto: Record<string, unknown>;
  datos_entrada: LineaMemoria[]; cargas: LineaMemoria[]; modelacion: LineaMemoria[];
  diseno: { grupo: string; cantidad: number; seccion: string; refuerzo: Record<string, unknown>;
            verificaciones: { nombre: string; demanda: number; capacidad: number; unidad: string; cumple: boolean; referencia: string }[] }[];
  no_verifica: string[]; advertencias: string[];
};
export type Diseno = {
  valor: {
    cumple: boolean; fallas: string[];
    deriva: { uso_max: number; cumple: boolean | null };
    columnas: ColumnaApi[]; vigas: VigaApi[];
    cantidades: { concreto_m3: number; acero_kg: number; encofrado_m2: number; costo_cop: number; co2_kg: number; area_construida_m2: number };
    memoria: Memoria;
    /** Falta mientras la API no se haya actualizado. */
    desplazamientos?: { centros: number[][]; casos: { x: Nivel[]; y: Nivel[] } };
  };
  advertencias: string[];
  supuestos: string[];
};

async function post<T>(ruta: string, cuerpo: unknown): Promise<T> {
  const { data: { session } } = await supabase.auth.getSession();
  const res = await fetch(`${BASE}${ruta}`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json",
               ...(session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {}) },
    body: JSON.stringify(cuerpo),
  });
  if (!res.ok) {
    if (res.status === 429) throw new Error("Vas muy rápido: se permiten 6 diseños por minuto. Espera un momento y vuelve a intentarlo.");
    const err = await res.json().catch(() => null);
    throw new Error(mensajeDeError(err, res.status));
  }
  return leerConSupuestos<T>(res);
}

export function solicitudDe(p: Proyecto) {
  return {
    nombre: p.nombre || "Edificio", divipola: p.divipola, grupo_uso: p.grupo_uso,
    luces_x_m: p.luces_x_m, luces_y_m: p.luces_y_m, alturas_piso_m: p.pisos.map((q) => q.altura_m),
    columnas_mm: p.pisos.map((q) => q.columna_mm), vigas_mm: p.pisos.map((q) => [q.viga_b_mm, q.viga_h_mm]),
    carga_muerta_kpa: p.carga_muerta_kpa, carga_viva_kpa: p.carga_viva_kpa, aa: p.aa, av: p.av, perfil_suelo: p.perfil_suelo,
    capacidad: p.capacidad, fc_mpa: p.fc_mpa, recubrimiento_mm: RECUBRIMIENTO_MM,
    viento: p.viento_m_s === null ? null : { v_m_s: p.viento_m_s, exposicion: "C" },
    ...(p.losa ? { losa: p.losa } : {}),
  };
}

export const disenar = (p: Proyecto) => post<Diseno>("/orquestador/edificio-3d/diseno", solicitudDe(p));

export type Zona = { municipio: string; departamento: string; codigo_dane: string; aa: number; av: number; zona: string; capacidad_minima: "DES" | "DMO" | "DMI" };
export const zonaSismica = (municipio: string, departamento: string) =>
  post<Zona>("/geopot/sismica", { municipio, ...(departamento.trim() ? { departamento } : {}) });

/** Las cantidades solo suman piezas con diseño: si falta alguna, el total sería menor que el real y no se muestra. */
export const cantidadesCompletas = (d: Diseno) => [...d.valor.columnas, ...d.valor.vigas].every((e) => e.diseno !== null);

// ── De la respuesta al dibujo ───────────────────────────────────────────────────────────────────────────────────
// Las mismas verificaciones de resistencia que muestra la portada (scripts/web/edificio_portada.py).
const DE_COLUMNA: [string, string][] = [["Cortante", "Cortante"]];
const DE_VIGA: [string, string][] = [["Flexión superior", "Flexión en el apoyo"], ["Flexión inferior", "Flexión en el vano"], ["Cortante", "Cortante"]];

function resistencia(vs: Verif[], cuales: [string, string][]): Comprobacion[] {
  return cuales.flatMap(([comienzo, nombre]) => {
    const de = vs.flatMap((v) => (v.nombre.startsWith(comienzo) && v.demanda !== null && v.capacidad
      ? [{ nombre, demanda: v.demanda, capacidad: v.capacidad, unidad: v.unidad, norma: v.norma, u: v.demanda / v.capacidad }] : []));
    return de.length ? [de.reduce((a, b) => (b.u > a.u ? b : a))] : [];
  });
}

/** Que haya armado no basta: vale el veredicto de cada verificación del motor, y sin ninguna no hay veredicto (#559). */
const cumplen = (vs: Verif[]) => vs.length > 0 && vs.every((v) => v.cumple);

const SIN_ARMADO = { cumple: false, barra: "0", estribo: "0", s_extremos: 0, s_centro: 0, verificaciones: [], u: 0 };

export function modeloDe(p: Proyecto, d: Diseno): ModeloEdificio {
  const v = d.valor;
  const mayor = (cs: Comprobacion[]) => Math.max(0, ...cs.map((c) => c.u));
  const cubierta = (ns: Nivel[]) => { const n = ns[ns.length - 1]; return Math.hypot(n.ux, n.uy); };
  const s = v.desplazamientos;
  return {
    luces_x: p.luces_x_m, luces_y: p.luces_y_m, alturas: p.pisos.map((q) => q.altura_m), recubrimiento_mm: RECUBRIMIENTO_MM,
    columnas: v.columnas.map((c) => {
      const base = { piso: c.piso, cantidad: c.n, cx: c.c, cy: c.c_y ?? c.c };
      if (!c.diseno) return { ...base, ...SIN_ARMADO, barras: 0, por_cara: 0, lo: 0 };
      const checks = [
        ...(c.biaxial !== null ? [{ nombre: "Carga axial y flexión biaxial", demanda: c.biaxial, capacidad: 1, unidad: "", norma: "C.10.3", u: c.biaxial }] : []),
        ...resistencia(c.diseno.verificaciones, DE_COLUMNA),
      ];
      return { ...base, cumple: cumplen(c.diseno.verificaciones) && (c.biaxial ?? 0) <= 1 + 1e-6, barras: c.diseno.n_barras, por_cara: c.diseno.n_por_cara, barra: c.diseno.barra, estribo: c.diseno.estribo,
               s_extremos: c.diseno.s_confinamiento_mm, s_centro: c.diseno.s_fuera_mm, lo: c.diseno.lo_mm, verificaciones: checks, u: mayor(checks) };
    }),
    vigas: v.vigas.map((g) => {
      const base = { nivel: g.nivel, cantidad: g.n, b: g.b, h: g.h };
      if (!g.diseno) return { ...base, ...SIN_ARMADO, superiores: 0, inferiores: 0 };
      const checks = resistencia(g.diseno.verificaciones, DE_VIGA);
      return { ...base, cumple: cumplen(g.diseno.verificaciones), superiores: g.diseno.n_superior, inferiores: g.diseno.n_inferior, barra: g.diseno.barra, estribo: g.diseno.estribo,
               s_extremos: g.diseno.s_confinamiento_mm, s_centro: g.diseno.s_centro_mm, verificaciones: checks, u: mayor(checks) };
    }),
    sismo: s ? { centros: s.centros, casos: s.casos, cubierta_mm: { x: cubierta(s.casos.x), y: cubierta(s.casos.y) } } : null,
  };
}

// ── Enlace para compartir: el proyecto viaja en el fragmento (#), que el navegador no envía a ningún servidor ───────
export function aEnlace(p: Proyecto): string {
  const bytes = new TextEncoder().encode(JSON.stringify(p));
  return btoa(Array.from(bytes, (b) => String.fromCharCode(b)).join("")).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

const esNum = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
const uno = <T extends string>(x: unknown, de: readonly T[]): x is T => de.includes(x as T);

/** null si el texto no es un proyecto válido. Los rangos los comprueba la API; aquí solo la forma. */
export function deEnlace(texto: string): Proyecto | null {
  try {
    const crudo = atob(texto.replace(/-/g, "+").replace(/_/g, "/"));
    const p = JSON.parse(new TextDecoder().decode(Uint8Array.from(crudo, (c) => c.charCodeAt(0)))) as Proyecto;
    const luces = (v: unknown) => Array.isArray(v) && v.length >= 1 && v.length <= MAX_VANOS && v.every(esNum);
    const bien =
      [p.nombre, p.municipio, p.departamento].every((t) => typeof t === "string" && t.length <= 120) &&
      (p.divipola === null || /^\d{5}$/.test(p.divipola)) &&
      [p.aa, p.av, p.carga_muerta_kpa, p.carga_viva_kpa, p.fc_mpa].every(esNum) && (p.viento_m_s === null || esNum(p.viento_m_s)) &&
      uno(p.capacidad, ["DES", "DMO", "DMI"]) && uno(p.perfil_suelo, ["A", "B", "C", "D", "E"]) && uno(p.grupo_uso, ["I", "II", "III", "IV"]) &&
      (p.losa == null || Object.hasOwn(LOSAS, p.losa)) && luces(p.luces_x_m) && luces(p.luces_y_m) && Array.isArray(p.pisos) && p.pisos.length >= 1 && p.pisos.length <= MAX_PISOS &&
      p.pisos.every((q) => [q.altura_m, q.columna_mm, q.viga_b_mm, q.viga_h_mm].every(esNum));
    if (!bien) return null;
    // Solo los campos conocidos: un enlace no puede meter otros en la solicitud.
    return {
      nombre: p.nombre, municipio: p.municipio, departamento: p.departamento, divipola: p.divipola, aa: p.aa, av: p.av, capacidad: p.capacidad,
      perfil_suelo: p.perfil_suelo, grupo_uso: p.grupo_uso, luces_x_m: p.luces_x_m, luces_y_m: p.luces_y_m,
      pisos: p.pisos.map(({ altura_m, columna_mm, viga_b_mm, viga_h_mm }) => ({ altura_m, columna_mm, viga_b_mm, viga_h_mm })),
      carga_muerta_kpa: p.carga_muerta_kpa, carga_viva_kpa: p.carga_viva_kpa, fc_mpa: p.fc_mpa, viento_m_s: p.viento_m_s, losa: p.losa ?? null,
    };
  } catch {
    return null;
  }
}
