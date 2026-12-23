import datos from "@/data/edificio_portada.json";

// Edificio que dibuja la escena 3D (#210). El de la portada sale de edificio_portada.json, generado por
// scripts/web/edificio_portada.py con el motor; el del diseñador, de la respuesta de la API (ver lib/edificio-api.ts).
// Aquí solo se ordenan los datos para la figura y el panel; ninguna cifra se escribe a mano.

export type Tipo = "columna" | "viga";
export type Modo = "concreto" | "flexion" | "cortante";
export type Direccion = "x" | "y";
export type Seleccion = { tipo: Tipo; piso: number };

export type Comprobacion = { nombre: string; demanda: number; capacidad: number; unidad: string; norma: string; u: number };
type Elemento = {
  cantidad: number;
  /** false: el motor no encontró un refuerzo que cumpla con esa sección; no hay armado ni utilización que mostrar. */
  cumple: boolean;
  barra: string;
  estribo: string;
  s_extremos: number;
  s_centro: number;
  verificaciones: Comprobacion[];
  u: number;
};
export type Columna = Elemento & { piso: number; cx: number; cy: number; barras: number; por_cara: number; lo: number };
export type Viga = Elemento & { nivel: number; b: number; h: number; superiores: number; inferiores: number };
export type Nivel = { ux: number; uy: number; rz: number; dux: number; duy: number };
export type SismoEdificio = { centros: number[][]; casos: Record<Direccion, Nivel[]>; cubierta_mm: Record<Direccion, number> };

export type ModeloEdificio = {
  luces_x: number[];
  luces_y: number[];
  alturas: number[];
  recubrimiento_mm: number;
  columnas: Columna[];
  vigas: Viga[];
  /** null si la respuesta no trae desplazamientos: entonces no se ofrece mover el edificio. */
  sismo: SismoEdificio | null;
};

export const EDIFICIO = datos;
export const MODELO_PORTADA: ModeloEdificio = {
  luces_x: datos.entrada.luces_x_m,
  luces_y: datos.entrada.luces_y_m,
  alturas: datos.entrada.alturas_piso_m,
  recubrimiento_mm: datos.entrada.recubrimiento_mm,
  columnas: datos.columnas.map((c) => ({ ...c, cumple: true })),
  vigas: datos.vigas.map((v) => ({ ...v, cumple: true })),
  sismo: datos.sismo,
};

/** Los desplazamientos calculados se ven poco a escala: la figura los multiplica por esto y lo dice al lado. */
export const AMPLIFICACION = 8;

export const elemento = (m: ModeloEdificio, s: Seleccion): Columna | Viga =>
  s.tipo === "columna" ? m.columnas[s.piso - 1] : m.vigas[s.piso - 1];

/** Fracción de resistencia usada; null si la pieza no cumple. */
export function utilizacion(m: ModeloEdificio, s: Seleccion, modo: Modo): number | null {
  const e = elemento(m, s);
  if (!e.cumple) return null;
  if (modo === "concreto") return e.u; // la mayor de todas
  const de = e.verificaciones.filter((v) => (v.nombre === "Cortante") === (modo === "cortante"));
  return de.length ? Math.max(...de.map((v) => v.u)) : e.u;
}

// Rampa de un solo sentido, de gris concreto a naranja del logo. Empieza en 40 %; por debajo queda en gris.
export const RAMPA = ["#DDE3EA", "#F2D2AE", "#EFAB68", "#E07A1F", "#B4480A"];
export const RAMPA_DESDE = 0.4;
export const CONCRETO = "#DDDAD3";
export const NO_CUMPLE = "#A11218";

export function colorDe(u: number | null): string {
  if (u === null) return NO_CUMPLE;
  const t = Math.min(1, Math.max(0, (u - RAMPA_DESDE) / (1 - RAMPA_DESDE))) * (RAMPA.length - 1);
  const i = Math.min(RAMPA.length - 2, Math.floor(t));
  const canal = (hex: string, k: number) => parseInt(hex.slice(1 + 2 * k, 3 + 2 * k), 16);
  const mezcla = [0, 1, 2].map((k) => Math.round(canal(RAMPA[i], k) + (canal(RAMPA[i + 1], k) - canal(RAMPA[i], k)) * (t - i)));
  return `#${mezcla.map((c) => c.toString(16).padStart(2, "0")).join("")}`;
}

/** Diámetro nominal de una barra por su número, en metros (octavos de pulgada). */
export const diametro = (numero: string) => (Number(numero) * 0.0254) / 8;
