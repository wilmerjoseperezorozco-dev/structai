import { recordarVersion } from "@/lib/version-motores";

/**
 * Lo que un motor supuso o dejó de revisar porque faltaba un dato (#1508). La API lo dice en una cabecera; aquí se guarda
 * junto al resultado, sin tocarlo, para que la pantalla lo muestre.
 */
export interface Supuesto {
  campo: string;
  nombre: string;
  tipo: "supone" | "no_revisa" | "por_defecto";
  texto: string;
}
export interface Supuestos {
  lista: Supuesto[];
  /** Cuántos no cupieron en la cabecera. */
  omitidos: number;
}

/** `ilegible`: la API mandó algo que no se pudo leer. `sin_cabecera`: no mandó nada. */
export type EstadoSupuestos = "recibidos" | "sin_cabecera" | "ilegible";
type Leidos = Supuestos & { estado: EstadoSupuestos };

const VACIO: Leidos = { lista: [], omitidos: 0, estado: "sin_cabecera" };
const porResultado = new WeakMap<object, Leidos>();

const TIPOS = ["supone", "no_revisa", "por_defecto"];
const esSupuesto = (x: unknown): x is Supuesto => {
  const s = x as Supuesto | null;
  return !!s && typeof s === "object" && [s.campo, s.nombre, s.texto].every((t) => typeof t === "string") && TIPOS.includes(s.tipo);
};
const conteo = (x: unknown): number => (typeof x === "number" && Number.isInteger(x) && x > 0 ? x : 0);

/** Lo que no tiene la forma esperada no se descarta en silencio: cuenta como omitido. */
function validar(lista: unknown, omitidos: unknown, estado: EstadoSupuestos): Leidos {
  if (!Array.isArray(lista)) return { ...VACIO, omitidos: conteo(omitidos), estado: "ilegible" };
  const buenos = lista.filter(esSupuesto);
  return { lista: buenos, omitidos: conteo(omitidos) + lista.length - buenos.length, estado };
}

export async function leerConSupuestos<T>(res: Response): Promise<T> {
  const datos = (await res.json()) as T;
  recordarVersion(res, datos);
  const crudo = res.headers.get("X-StructAI-Supuestos");
  if (crudo && datos !== null && typeof datos === "object") {
    try {
      const c = JSON.parse(crudo) as Partial<Supuestos> | null;
      porResultado.set(datos, validar(c?.lista, c?.omitidos, "recibidos"));
    } catch {
      // Una cabecera cortada en el camino no debe tumbar un cálculo válido, pero sí se dice.
      porResultado.set(datos, { ...VACIO, estado: "ilegible" });
    }
  }
  return datos;
}

const INICIO = { supone: "se supuso ", no_revisa: "no se revisó ", por_defecto: "valor por defecto " } as const;
/** «se supuso …» o «no se revisó …», igual en la pantalla y en la memoria. */
export const fraseDe = (s: Supuesto): string => INICIO[s.tipo] + s.texto;

export const supuestosDe = (datos: object): Leidos => porResultado.get(datos) ?? VACIO;

/** Lo que se guarda en `notas` junto al cálculo. */
export function notasDeSupuestos(datos: object) {
  const { lista, omitidos, estado } = supuestosDe(datos);
  return { supuestos: lista, supuestos_omitidos: omitidos, supuestos_estado: estado };
}

/** Devuelve a un resultado reabierto los supuestos con que se guardó (#1610). */
export function restaurarSupuestos(datos: object, notas: Record<string, unknown>): void {
  if (notas.supuestos === undefined) return; // guardado antes de que se registraran: queda como «sin_cabecera»
  const leidos = validar(notas.supuestos, notas.supuestos_omitidos, "recibidos");
  const guardado = notas.supuestos_estado;
  // Antes no se guardaba el estado: una lista vacía de entonces no distingue «no supuso nada» de «no lo dijo».
  if (guardado === "ilegible" || (guardado !== "recibidos" && leidos.estado === "recibidos" && leidos.lista.length === 0 && leidos.omitidos === 0))
    leidos.estado = guardado === "ilegible" ? "ilegible" : "sin_cabecera";
  porResultado.set(datos, leidos);
}

export const SUPUESTOS_ILEGIBLES = "No se pudo leer qué supuso el motor en este cálculo. Vuelve a calcularlo antes de usarlo.";

export const SUPUESTOS_SIN_REGISTRO = "Este cálculo no registra si el motor supuso algún dato que faltaba.";

/** Lo mismo que avisa la pantalla, para que la memoria impresa también lo diga. */
export function filasDeSupuestos(datos: object, nombres: Record<string, string> = {}): { etiqueta: string; valor: string }[] {
  const { lista, omitidos, estado } = supuestosDe(datos);
  return [
    ...lista.map((s) => ({ etiqueta: nombres[s.campo] ?? s.nombre, valor: `Sin dato: ${fraseDe(s)}` })),
    ...(omitidos > 0 ? [{ etiqueta: "Otros supuestos", valor: `Hay ${omitidos} más que no se recibieron completos` }] : []),
    ...(estado === "ilegible" ? [{ etiqueta: "Supuestos del motor", valor: SUPUESTOS_ILEGIBLES }] : []),
  ];
}
