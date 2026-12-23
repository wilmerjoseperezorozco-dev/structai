/**
 * Cliente tipado para el backend FastAPI de StructAI
 * Base URL: NEXT_PUBLIC_API_URL (default http://localhost:8000)
 */

import { supabase } from "@/lib/supabase";
import { mensajeDeError } from "@/lib/error-api";

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

// ── Types ────────────────────────────────────────────────────────────────────

export interface FuenteChunk {
  norma: string;
  seccion: string;
  contenido_preview: string;
  /** Orden relativo dentro de la consulta; no es una probabilidad: no mostrarlo como porcentaje (#1371). */
  score: number;
  chunk_id?: string | null;
  /** Primeros 16 hex del SHA-256 del fragmento recuperado. */
  huella?: string | null;
  estado_vigencia?: "vigente" | "no_confirmada" | "modificada" | "derogada_parcial" | "derogada_total" | null;
  aviso_vigencia?: string | null;
}

export interface AskResponse {
  respuesta: string;
  normas_citadas: string[];
  normas_detectadas_router: string[];
  fuentes: FuenteChunk[];
  chunks_usados: number;
  latencia_ms: number;
  // Garantía determinística (issue #18): /ask siempre consulta normativa
  // general, así que el backend siempre la incluye (nunca null acá, a
  // diferencia de ConsultarResponse). Ver ConsultarResponse para el detalle.
  aviso_responsabilidad: string;
  // Ver ConsultarResponse.consulta_id -- mismo propósito (idea 7).
  consulta_id?: string | null;
}

/** Respuesta del agente delegador (/consultar) — cualquier dominio de
 * ingeniería (normativa general, aquai, geopot, vías, gerencia, precios APU). */
export interface ConsultarResponse {
  dominio: string;
  dominio_label: string;
  respuesta: string;
  normas_citadas: string[];
  fuentes: FuenteChunk[];
  chunks_usados: number;
  latencia_ms: number;
  // Garantía determinística (issue #18): null para apu_precios/gerencia,
  // texto fijo (nunca generado por el LLM) para dominios de diseño. El
  // componente que renderiza esto debe mostrarlo aparte del markdown de
  // `respuesta`, nunca mezclado con el texto generado.
  aviso_responsabilidad: string | null;
  // id real en consultas_history (idea 7, feedback cerrado) -- null si el
  // backend no pudo registrar la consulta (best-effort). Sin esto no hay
  // forma de mandar POST /consultas/{id}/feedback sobre ESTA respuesta.
  consulta_id?: string | null;
}

export interface APUItem {
  id: string;
  descripcion: string;
  unidad: string;
  capitulo: string;
  precio_unitario: number;
  ic90_inf: number;
  ic90_sup: number;
  incertidumbre_pct: number;
  norma_ref?: string;
}

export interface APUDesglose {
  actividad_id: string;
  descripcion: string;
  unidad: string;
  capitulo: string;
  costo_materiales: number;
  costo_mano_obra: number;
  costo_equipo: number;
  costo_directo: number;
  aiu: number;
  precio_unitario: number;
  pu_p05: number;
  pu_p95: number;
  pu_std: number;
  norma_ref?: string;
  uuid_trazabilidad: string;
  timestamp: string;
}

export interface DeteccionElemento {
  clase: string;
  confianza: number;
  bbox: [number, number, number, number];
  apu_sugerido_id?: string;
  apu_descripcion?: string;
  alerta_seguridad?: string;
  norma_ref_seguridad?: string;
}

export interface DetectResponse {
  elementos_detectados: DeteccionElemento[];
  imagen_ancho: number;
  imagen_alto: number;
  modelo_version: string;
  latencia_ms: number;
  modo: "onnx" | "stub" | "stub_fallback";
}

/** Inventario de movimientos en masa (SIMMA) cercanos a un municipio, en
 * vivo desde el SGC -- null si no había coordenadas o el servicio no
 * respondió (nunca bloquea el resto del resultado). */
export interface MovimientosMasaCercanos {
  total: number;
  truncado: boolean;
  por_tipo: Record<string, number>;
  radio_km: number;
}

/** Registro de amenaza sísmica NSR-10 de un municipio, en vivo desde el
 * servicio geográfico del SGC (Servicio Geológico Colombiano). */
export interface AmenazaSismicaMunicipio {
  municipio: string;
  departamento: string;
  aa: number;
  av: number;
  ae: number | null;
  ad: number | null;
  zona: string | null;
  latitud?: number | null;
  longitud?: number | null;
  movimientos_masa?: MovimientosMasaCercanos | null;
}

export interface HealthResponse {
  status: string;
  version: string;
  modulos: {
    rag_multi_norma: boolean;
    motor_apu: boolean;
    yolo_onnx: boolean;
    yolo_deps: boolean;
  };
  apu_count: number;
}

// ── Helpers ──────────────────────────────────────────────────────────────────

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  // /ask, /consultar, /detect y /apu/calculate requieren JWT de Supabase en
  // el backend — se adjunta acá para no repetirlo en cada función de abajo.
  // Endpoints que no lo requieren (/health, /apu/list) simplemente lo ignoran.
  const { data: { session } } = await supabase.auth.getSession();
  const authHeader: Record<string, string> = session?.access_token
    ? { Authorization: `Bearer ${session.access_token}` }
    : {};

  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Accept": "application/json", ...authHeader, ...init?.headers },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(mensajeDeError(err, res.status));
  }
  return res.json() as Promise<T>;
}

/** Como api(), pero para respuestas binarias (.xlsx) en vez de JSON. */
async function apiBlob(path: string, init?: RequestInit): Promise<Blob> {
  const { data: { session } } = await supabase.auth.getSession();
  const authHeader: Record<string, string> = session?.access_token
    ? { Authorization: `Bearer ${session.access_token}` }
    : {};

  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { ...authHeader, ...init?.headers },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(mensajeDeError(err, res.status));
  }
  return res.blob();
}

/** Dispara la descarga de un Blob en el navegador con el nombre dado. */
export function descargarBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// ── Endpoints ────────────────────────────────────────────────────────────────

/** Consulta normativa RAG multi-norma NTC/NSR-10 (sin enrutamiento de dominio —
 * usar consultarDelegado() para el chat principal, este queda para casos que
 * necesiten forzar una norma específica vía norma_hint). */
export async function askNorma(
  pregunta: string,
  norma_hint?: string,
  top_k = 10
): Promise<AskResponse> {
  return api<AskResponse>("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pregunta, norma_hint, top_k }),
  });
}

/** Punto de entrada único del chat: detecta el dominio de la pregunta
 * (normativa general, aquai, geopot, vías, gerencia, precios APU
 * Barranquilla/Atlántico) y responde con la fuente correcta. */
export async function consultarDelegado(
  pregunta: string,
  top_k = 10
): Promise<ConsultarResponse> {
  return api<ConsultarResponse>("/consultar", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pregunta, top_k }),
  });
}

/** Feedback 👍/👎 sobre una respuesta puntual ya dada (idea 7, feedback
 * cerrado) -- `consultaId` es el `consulta_id` que /ask o /consultar
 * devolvieron para esa respuesta específica. */
export async function enviarFeedback(
  consultaId: string,
  util: boolean,
  comentario?: string
): Promise<void> {
  await api(`/consultas/${consultaId}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ util, comentario: comentario ?? null }),
  });
}

/** Detecta elementos estructurales en imagen (YOLO ONNX / stub) */
export async function detectImage(file: File): Promise<DetectResponse> {
  const form = new FormData();
  form.append("image", file);
  return api<DetectResponse>("/detect", { method: "POST", body: form });
}

/** Lista todos los APUs del catálogo de precios de referencia 2026 */
export async function listAPU(): Promise<APUItem[]> {
  return api<APUItem[]>("/apu/list");
}

/** Calcula APU completo con Monte Carlo para una actividad */
export async function calculateAPU(
  actividad_id: string,
  cantidad = 1,
  proyecto_nombre?: string
): Promise<APUDesglose> {
  const form = new FormData();
  form.append("actividad_id", actividad_id);
  form.append("cantidad", String(cantidad));
  if (proyecto_nombre) form.append("proyecto_nombre", proyecto_nombre);
  return api<APUDesglose>("/apu/calculate", { method: "POST", body: form });
}

/** Descarga la plantilla .xlsx para calcular APU en lote */
export async function descargarPlantillaAPU(): Promise<Blob> {
  return apiBlob("/apu/plantilla");
}

/** Sube una plantilla .xlsx llena y devuelve el .xlsx con el presupuesto calculado */
export async function calcularLoteAPU(file: File): Promise<Blob> {
  const form = new FormData();
  form.append("archivo", file);
  return apiBlob("/apu/calculate-batch", { method: "POST", body: form });
}

/** Health check del backend */
export async function healthCheck(): Promise<HealthResponse> {
  return api<HealthResponse>("/health");
}

/** Debug: qué normas detecta el router */
export async function debugRoute(q: string) {
  return api<{ query: string; normas_detectadas: string[]; total: number }>(
    `/ask/route?q=${encodeURIComponent(q)}`
  );
}

/** Zona de amenaza sísmica NSR-10 de un municipio, en vivo desde el SGC.
 * Devuelve null si el municipio no se reconoce (404) en vez de lanzar —
 * es un dato de contexto opcional, nunca debe tumbar el flujo que lo usa. */
export async function getAmenazaSismica(municipio: string): Promise<AmenazaSismicaMunicipio | null> {
  try {
    return await api<AmenazaSismicaMunicipio>(`/amenaza-sismica?municipio=${encodeURIComponent(municipio)}`);
  } catch {
    return null;
  }
}

// ── Formatters ───────────────────────────────────────────────────────────────

export const formatCOP = (n: number) =>
  new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency: "COP",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(n);

export const CLASE_LABEL: Record<string, string> = {
  // Modelo de elementos estructurales (packages/yolo/) — 7 clases, foco
  // actual. Ver packages/yolo/README.md para el estado del dataset/entrenamiento.
  acero_refuerzo: "Acero de refuerzo",
  viga:           "Viga estructural",
  columna:        "Columna estructural",
  muro:           "Muro",
  formaleta:      "Formaleta / encofrado",
  tuberia:        "Tubería",
  trabajador:     "Trabajador",
  // Clases de un catálogo APU más amplio sin modelo entrenado correspondiente
  // (no forman parte de CLASES_MODELO en apps/api/main.py todavía)
  placa_aligerada: "Placa aligerada",
  muro_bloque_15:  "Muro bloque e=15 cm",
  muro_bloque_10:  "Muro bloque e=10 cm",
  muro_concreto:   "Muro concreto 10 cm",
  zapata:          "Zapata aislada",
  excavacion:      "Excavación",
};
