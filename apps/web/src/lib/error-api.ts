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
}

export function mensajeDeError(cuerpo: unknown, status: number): string {
  const detail = (cuerpo as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d: ErrorValidacion) => {
        const campo = (d.loc ?? []).filter((x) => x !== "body").join(".");
        const msg = (d.msg ?? "dato no válido").replace(/^Value error, /, "");
        return campo ? `${campo}: ${msg}` : msg;
      })
      .join(" · ");
  }
  if (detail && typeof detail === "object") return JSON.stringify(detail);
  return `Error ${status}`;
}
