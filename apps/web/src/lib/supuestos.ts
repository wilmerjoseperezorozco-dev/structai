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

const VACIO: Supuestos = { lista: [], omitidos: 0 };
const porResultado = new WeakMap<object, Supuestos>();

export async function leerConSupuestos<T>(res: Response): Promise<T> {
  const datos = (await res.json()) as T;
  const crudo = res.headers.get("X-StructAI-Supuestos");
  if (crudo && datos !== null && typeof datos === "object") {
    try {
      porResultado.set(datos, JSON.parse(crudo) as Supuestos);
    } catch {
      // Una cabecera cortada en el camino no debe tumbar un cálculo válido.
    }
  }
  return datos;
}

const INICIO = { supone: "se supuso ", no_revisa: "no se revisó ", por_defecto: "valor por defecto " } as const;
/** «se supuso …» o «no se revisó …», igual en la pantalla y en la memoria. */
export const fraseDe = (s: Supuesto): string => INICIO[s.tipo] + s.texto;

export const supuestosDe = (datos: object): Supuestos => porResultado.get(datos) ?? VACIO;
