import type { ModuloSpec } from "@/components/PanelModulos";
import { AQUAI_MODULES } from "@/components/aquai/moduleSpecs";
import { CIMENTACIONES_MODULES } from "@/components/cimentaciones/moduleSpecs";
import { GEOPOT_MODULES } from "@/components/geopot/moduleSpecs";
import { GERENCIA_MODULES } from "@/components/gerencia/moduleSpecs";
import { VIAS_MODULES } from "@/components/vias/moduleSpecs";
import { supabase } from "@/lib/supabase";
import { estadoVersion, grupoMotor, versionesMotores, type EstadoVersion } from "@/lib/version-motores";

/** Cálculos que los paneles guardan con «Guardar en Proyectos». Cada panel escribe en su tabla; la página Proyectos los lee todos. */
export interface Guardado {
  id: string;
  tabla: string;
  area: string;
  modulo: string;
  nombre: string;
  entradas: Record<string, unknown>;
  resultados: Record<string, unknown>;
  creado: string;
  /** Con qué se dibuja el resultado y los datos como se leían en el formulario. Sin esto se listan los campos. */
  informe?: ModuloSpec["informe"];
  datos: { etiqueta: string; valor: string }[];
  /** Frente al motor de hoy; null si no se pudo consultar. */
  version: EstadoVersion | null;
}

type Modulo = Pick<ModuloSpec, "id" | "label" | "informe">;
const TABLAS: { tabla: string; area: string; modulos: readonly Modulo[] }[] = [
  { tabla: "aquai_proyectos", area: "Acueducto", modulos: AQUAI_MODULES },
  { tabla: "geopot_proyectos", area: "Geotecnia y sismo", modulos: [...GEOPOT_MODULES, ...CIMENTACIONES_MODULES] },
  { tabla: "vias_proyectos", area: "Vías", modulos: VIAS_MODULES },
  { tabla: "gerencia_proyectos", area: "Gerencia", modulos: GERENCIA_MODULES },
];

const objeto = (x: unknown): Record<string, unknown> => (x && typeof x === "object" && !Array.isArray(x) ? (x as Record<string, unknown>) : {});

export async function cargarGuardados(userId: string): Promise<{ calculos: Guardado[]; fallaron: string[] }> {
  const hoy = versionesMotores();
  const partes = await Promise.all(
    TABLAS.map(async ({ tabla, area, modulos }) => {
      const { data, error } = await supabase
        .from(tabla)
        .select("id, nombre_proyecto, entradas, resultados, notas, created_at")
        .eq("user_id", userId)
        .order("created_at", { ascending: false });
      if (error) return { calculos: [], fallo: area };
      const versiones = await hoy;
      const calculos = (data ?? []).map((f): Guardado => {
        const notas = objeto(f.notas), mod = modulos.find((m) => m.id === notas.modulo);
        return {
          id: f.id, tabla, area, nombre: f.nombre_proyecto, creado: f.created_at,
          modulo: mod?.label ?? "Cálculo", // un módulo retirado conserva su resultado
          entradas: objeto(f.entradas), resultados: objeto(f.resultados),
          informe: mod?.informe,
          version: estadoVersion(notas.version_motor, versiones?.[grupoMotor(tabla, String(notas.modulo))]),
          datos: Array.isArray(notas.datos) ? notas.datos.map((d) => ({ etiqueta: String(objeto(d).etiqueta ?? ""), valor: String(objeto(d).valor ?? "") })) : [],
        };
      });
      return { calculos, fallo: null };
    })
  );
  return {
    calculos: partes.flatMap((p) => p.calculos).sort((a, b) => b.creado.localeCompare(a.creado)),
    fallaron: partes.flatMap((p) => (p.fallo ? [p.fallo] : [])),
  };
}

/** Borra un cálculo propio (la base solo deja borrar lo del usuario). Devuelve el mensaje si falla. */
export async function borrarGuardado(c: Guardado): Promise<string | null> {
  const { data, error } = await supabase.from(c.tabla).delete().eq("id", c.id).select("id");
  return error || !data?.length ? "No se pudo borrar. Recarga la página e intenta de nuevo." : null;
}
