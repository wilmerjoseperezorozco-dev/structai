/**
 * Cliente tipado para motor-priorizacion (#378) — apps/api/routers/priorizacion.py.
 * Mismo patrón que src/lib/vias-api.ts: JWT de Supabase y mensajes de error legibles.
 */

import { supabase } from "@/lib/supabase";
import { mensajeDeError } from "@/lib/error-api";

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

export interface OpcionIntervencion {
  nombre: string;
  costo_por_vivienda: number;
  riesgo_residual: number;
  /** «demoler_reconstruir»: demoler y construir de nuevo (#390). */
  tipo?: "intervencion" | "demoler_reconstruir";
  /** Solo para demoler_reconstruir: costo del escombro por vivienda (COP); 0 si ya está en costo_por_vivienda. */
  costo_escombro_por_vivienda?: number | null;
}

/** Obra que cubre todas las viviendas del grupo (estabilización, drenaje, muro) — #394. */
export interface ObraGrupo {
  nombre: string;
  costo_total: number;
  /** Fracción del riesgo que queda en cada vivienda del grupo después de la obra (entre 0 y 1, sin incluirlos). */
  factor_riesgo: number;
}

export interface GrupoVivienda {
  id: string;
  zona: string;
  viviendas: number;
  ocupantes_por_vivienda: number;
  riesgo_base: number;
  opciones: OpcionIntervencion[];
  obras_grupo?: ObraGrupo[];
}

export interface PriorizacionPedido {
  grupos: GrupoVivienda[];
  presupuesto: number;
  reduccion_minima_por_zona: number;
  puntos_curva: number;
}

export interface Asignacion {
  grupo: string;
  zona: string;
  opcion: string;
  viviendas: number;
  costo: number;
  riesgo_reducido: number;
  eficiencia: number;
  /** «vivienda»: opción por vivienda; «grupo»: obra que cubre todo el grupo. */
  tipo?: "vivienda" | "grupo";
}

/** `no_determinado`: no se encontró asignación, pero tampoco se demostró que no exista. */
export type EstadoSolucion = "factible" | "inviable" | "no_determinado";

export interface PuntoCurva {
  presupuesto: number;
  factible: boolean;
  estado?: EstadoSolucion;
  riesgo_reducido: number | null;
  costo: number | null;
  /** Falta mientras la API no se haya actualizado. */
  exacta?: boolean | null;
  brecha?: number | null;
}

export interface EscenarioSensibilidad {
  descripcion: string;
  factible: boolean;
  estado?: EstadoSolucion;
  riesgo_reducido: number | null;
  coincidencia_asignacion: number | null;
}

export interface PriorizacionRespuesta {
  asignaciones: Asignacion[];
  optimo_exacto: boolean;
  brecha_optimalidad: number;
  costo_total: number;
  presupuesto_sin_usar: number;
  riesgo_base_total: number;
  riesgo_reducido_total: number;
  por_zona: Record<string, { riesgo_base: number; riesgo_reducido: number; fraccion_reducida: number; costo: number }>;
  curva_presupuesto: PuntoCurva[];
  sensibilidad: Record<string, EscenarioSensibilidad>;
  aviso_priorizacion: string;
  resultados: Record<string, { advertencias?: string[]; en_borde_dominio?: boolean }>;
  metodologia: string;
  aviso_responsabilidad: string;
}

export async function priorizarVivienda(pedido: PriorizacionPedido): Promise<PriorizacionRespuesta> {
  const { data: { session } } = await supabase.auth.getSession();
  const res = await fetch(`${BASE}/priorizacion/vivienda`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {}),
    },
    body: JSON.stringify(pedido),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(mensajeDeError(err, res.status));
  }
  return res.json() as Promise<PriorizacionRespuesta>;
}
