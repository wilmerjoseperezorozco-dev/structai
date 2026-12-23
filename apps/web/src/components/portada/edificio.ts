import datos from "@/data/edificio_portada.json";

// Datos del edificio de la portada (#210), generados por scripts/web/edificio_portada.py con el motor. Aquí solo se
// ordenan para la figura y el panel; ninguna cifra se escribe a mano.

export type Tipo = "columna" | "viga";
export type Modo = "concreto" | "flexion" | "cortante";
export type Direccion = "x" | "y";
export type Seleccion = { tipo: Tipo; piso: number };

export const EDIFICIO = datos;
export const PISOS = datos.columnas.length;
/** Los desplazamientos calculados se ven poco a escala: la figura los multiplica por esto y lo dice al lado. */
export const AMPLIFICACION = 8;

export const elemento = (s: Seleccion) =>
  s.tipo === "columna" ? datos.columnas[s.piso - 1] : datos.vigas[s.piso - 1];

export function utilizacion(s: Seleccion, modo: Modo): number {
  const e = elemento(s);
  if (modo === "concreto") return e.u; // la mayor de todas
  const de = e.verificaciones.filter((v) => (v.nombre === "Cortante") === (modo === "cortante"));
  return Math.max(...de.map((v) => v.u));
}

// Rampa de un solo sentido, de gris concreto a naranja del logo. Empieza en 40 % porque ningún elemento baja de ahí.
export const RAMPA = ["#DDE3EA", "#F2D2AE", "#EFAB68", "#E07A1F", "#B4480A"];
export const RAMPA_DESDE = 0.4;
export const CONCRETO = "#DDDAD3";

export function colorDe(u: number): string {
  const t = Math.min(1, Math.max(0, (u - RAMPA_DESDE) / (1 - RAMPA_DESDE))) * (RAMPA.length - 1);
  const i = Math.min(RAMPA.length - 2, Math.floor(t));
  const canal = (hex: string, k: number) => parseInt(hex.slice(1 + 2 * k, 3 + 2 * k), 16);
  const mezcla = [0, 1, 2].map((k) => Math.round(canal(RAMPA[i], k) + (canal(RAMPA[i + 1], k) - canal(RAMPA[i], k)) * (t - i)));
  return `#${mezcla.map((c) => c.toString(16).padStart(2, "0")).join("")}`;
}

/** Diámetro nominal de una barra por su número, en metros (octavos de pulgada). */
export const diametro = (numero: string) => (Number(numero) * 0.0254) / 8;
