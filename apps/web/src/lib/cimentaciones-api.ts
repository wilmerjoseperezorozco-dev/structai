/** Zapata, muro de contención y pilotes (apps/api/routers/concreto.py y pilotes.py). */
import { supabase } from "@/lib/supabase";
import { mensajeDeError } from "@/lib/error-api";
import { leerConSupuestos } from "@/lib/supuestos";

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

/** Lo que todo motor con contrato uniforme devuelve además de su valor. */
export interface ResultadoMotor<V> {
  valor: V;
  ecuacion: string;
  referencia_normativa: string;
  supuestos: string[];
  advertencias: string[];
  en_borde_dominio: boolean;
  aviso_responsabilidad_profesional: string;
}

export interface VerificacionZapata {
  norma: string;
  nombre: string;
  demanda: number;
  capacidad: number;
  unidad: string;
  cumple: boolean;
  sentido: "minimo" | "maximo";
}

export interface ValorZapata {
  Lx_m: number;
  Ly_m: number;
  h_mm: number;
  d_mm: number;
  barras_x: string;
  barras_y: string;
  volumen_concreto_m3: number;
  masa_acero_kg: number;
  recubrimiento_mm: number;
  cumple: boolean | null;
  cumple_verificaciones_ejecutadas: boolean;
  estado_asentamiento: "verificado_geotecnico" | "estimado_balasto" | "no_evaluado";
  verificaciones: VerificacionZapata[];
}

export interface ValorMuro {
  cumple: boolean;
  tipologia: "estandar" | "dentellon";
  sismo_revisado: boolean;
  geometria: {
    altura_pantalla_m: number;
    espesor_zapata_m: number;
    ancho_base_m: number;
    puntera_m: number;
    talon_m: number;
    espesor_corona_m: number;
    espesor_base_m: number;
    dentellon_profundidad_m: number;
    dentellon_ancho_m: number;
    desplante_m: number;
    desnivel_m: number;
    contorno: number[][];
  };
  empuje_kn_m: number;
  verificaciones: {
    condicion: "estatica" | "sismica";
    nombre: string;
    norma: string;
    valor: number;
    limite: number;
    sentido: "minimo" | "maximo";
    unidad: string;
    cumple: boolean;
  }[];
  refuerzo: {
    elemento: "pantalla" | "puntera" | "talon" | "dentellon";
    cara: string;
    barra: string;
    separacion_mm: number;
    as_requerido_mm2_m: number;
    as_provisto_mm2_m: number;
    as_minimo_mm2_m: number;
  }[];
  acero_horizontal_pantalla: string;
  acero_vertical_frontal_pantalla: string;
  cantidades: { concreto_m3_m: number; acero_kg_m: number; encofrado_m2_m: number };
}

export interface ValorPilotes {
  capacidad_pilote_kn: number;
  capacidad_grupo_kn: number;
  razon_demanda_capacidad: number;
  cumple: boolean | null;
  estado_verificacion: "cumple" | "no_cumple" | "no_verificado";
  gobierna: string;
  individual: {
    qs_ult_kn: number;
    qs_adm_kn: number;
    qp_ult_kn: number;
    qp_adm_kn: number;
    fs_punta: number;
    metodo_punta: string;
    qs_ult_por_estrato_kn: Record<string, number>;
  };
  modos_adm_kn: Record<string, number>;
}

async function post(ruta: string, cuerpo: Record<string, unknown>): Promise<Record<string, unknown>> {
  const { data: { session } } = await supabase.auth.getSession();
  const res = await fetch(`${BASE}${ruta}`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {}),
    },
    body: JSON.stringify(cuerpo),
  });
  if (!res.ok) throw new Error(mensajeDeError(await res.json().catch(() => null), res.status));
  return leerConSupuestos<Record<string, unknown>>(res);
}

export const disenarZapata = (c: Record<string, unknown>) => post("/concreto/zapata", c);
export const disenarMuro = (c: Record<string, unknown>) => post("/concreto/muro-contencion", c);
export const capacidadPilotes = (c: Record<string, unknown>) => post("/pilotes/capacidad", c);
