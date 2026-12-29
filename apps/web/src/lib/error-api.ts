/**
 * Convierte el cuerpo de error de la API en un mensaje legible.
 *
 * FastAPI responde 422 de dos formas: `detail` como texto (errores de dominio
 * que lanzan los motores, p. ej. «ASTM D2487 necesita LL e IP») o como lista
 * de errores de validación de pydantic ({loc, msg, type}). Antes se pasaba
 * `detail` directo a `new Error(...)` y la lista se mostraba como
 * «[object Object]» (docs/PROTOCOLO_CALIDAD.md, R6).
 */
interface ErrorValidacion {
  loc?: (string | number)[];
  msg?: string;
  type?: string;
  ctx?: Record<string, unknown>;
}

/** Los dos que Pydantic da en inglés y el usuario más necesita entender. */
const PROPIOS: Record<string, string> = {
  missing: "falta este dato",
  extra_forbidden: "este cálculo no usa ese dato; revisa el nombre",
};

const num = (v: unknown) => (typeof v === "number" ? v.toLocaleString("es-CO", { maximumFractionDigits: 6 }) : null);

/** Valor fuera de la cota física: casi siempre es una unidad equivocada (kg/cm² donde van MPa). */
function fueraDeCota(d: ErrorValidacion): string | null {
  const c = d.ctx ?? {};
  switch (d.type) {
    case "less_than_equal": return num(c.le) && `debe ser ${num(c.le)} o menos; revisa la unidad`;
    case "less_than": return num(c.lt) && `debe ser menor que ${num(c.lt)}; revisa la unidad`;
    case "greater_than_equal": return num(c.ge) && `debe ser ${num(c.ge)} o más`;
    case "greater_than": return num(c.gt) && `debe ser mayor que ${num(c.gt)}`;
    default: return null;
  }
}

export function mensajeDeError(cuerpo: unknown, status: number): string {
  const detail = (cuerpo as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d: ErrorValidacion) => {
        const campo = (d.loc ?? []).filter((x) => x !== "body").join(".");
        const msg = PROPIOS[d.type ?? ""] ?? fueraDeCota(d) ?? (d.msg ?? "dato no válido").replace(/^Value error, /, "");
        return campo ? `${campo}: ${msg}` : msg;
      })
      .join(" · ");
  }
  if (detail && typeof detail === "object") return JSON.stringify(detail);
  return `Error ${status}`;
}
