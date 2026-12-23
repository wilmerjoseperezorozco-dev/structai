import { mensajeDeError } from "@/lib/error-api";

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

export type Periodo = "mensual" | "anual";
export type Cobro = { tipo: "cobro"; url: string } | { tipo: "no_disponible" } | { tipo: "error"; mensaje: string };

export async function crearCobro(periodo: Periodo, token: string): Promise<Cobro> {
  const res = await fetch(`${BASE}/pagos/checkout`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ periodo }),
  });
  const cuerpo = await res.json().catch(() => null);
  // 404: la API todavía no tiene la ruta. 503: Wompi sin llaves o la base caída.
  if (res.status === 404 || res.status === 503) return { tipo: "no_disponible" };
  if (!res.ok) return { tipo: "error", mensaje: mensajeDeError(cuerpo, res.status) };
  const url = (cuerpo as { url?: unknown } | null)?.url;
  // Solo se sale hacia Wompi, venga lo que venga en la respuesta.
  if (typeof url !== "string" || !url.startsWith("https://checkout.wompi.co/p/")) return { tipo: "no_disponible" };
  return { tipo: "cobro", url };
}
