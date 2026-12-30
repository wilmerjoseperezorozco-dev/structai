import type { ModuloSpec } from "@/components/PanelModulos";
import { AQUAI_MODULES } from "@/components/aquai/moduleSpecs";
import { CIMENTACIONES_MODULES } from "@/components/cimentaciones/moduleSpecs";
import { GEOPOT_MODULES } from "@/components/geopot/moduleSpecs";
import { GERENCIA_MODULES } from "@/components/gerencia/moduleSpecs";
import { VIAS_MODULES } from "@/components/vias/moduleSpecs";
import { filasDeSupuestos, restaurarSupuestos, SUPUESTOS_SIN_REGISTRO, supuestosDe } from "@/lib/supuestos";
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
  /** Etiqueta de cada campo del formulario, para nombrar lo que el motor supuso. */
  nombres: Record<string, string>;
  /** Frente al motor de hoy; null si no se pudo consultar. */
  version: EstadoVersion | null;
}

type Modulo = Pick<ModuloSpec, "id" | "label" | "informe" | "fields">;
const TABLAS: { tabla: string; area: string; modulos: readonly Modulo[] }[] = [
  { tabla: "aquai_proyectos", area: "Acueducto", modulos: AQUAI_MODULES },
  { tabla: "geopot_proyectos", area: "Geotecnia y sismo", modulos: [...GEOPOT_MODULES, ...CIMENTACIONES_MODULES] },
  { tabla: "vias_proyectos", area: "Vías", modulos: VIAS_MODULES },
  { tabla: "gerencia_proyectos", area: "Gerencia", modulos: GERENCIA_MODULES },
];

const objeto = (x: unknown): Record<string, unknown> => (x && typeof x === "object" && !Array.isArray(x) ? (x as Record<string, unknown>) : {});

const PAGINA = 1000;

/**
 * Todas las filas de una tabla. La base corta cada respuesta en un máximo de filas sin avisar (#1611), así que se pide por páginas y se
 * compara con el total. null si falla una página o el total no cuadra: una lista incompleta no se muestra como completa.
 */
async function todasLasFilas(tabla: string, userId: string) {
  const pedir = (desde: number) =>
    supabase
      .from(tabla)
      .select("id, nombre_proyecto, entradas, resultados, notas, created_at", { count: "exact" })
      .eq("user_id", userId)
      .order("created_at", { ascending: false })
      .order("id")
      .range(desde, desde + PAGINA - 1);
  type Fila = NonNullable<Awaited<ReturnType<typeof pedir>>["data"]>[number];
  const filas = new Map<string, Fila>(); // por id: si se guarda algo entre dos páginas, una fila puede venir repetida
  for (let desde = 0; ; ) {
    const { data, count, error } = await pedir(desde);
    if (error || !data) return null;
    const antes = filas.size;
    for (const f of data) filas.set(f.id, f);
    desde += data.length;
    // Sin total no se sabe si faltan: se sigue pidiendo hasta que una página no traiga nada nuevo.
    if (count === null ? filas.size === antes : data.length === 0 || desde >= count) return filas.size >= (count ?? 0) ? [...filas.values()] : null;
  }
}

export async function cargarGuardados(userId: string): Promise<{ calculos: Guardado[]; fallaron: string[] }> {
  const hoy = versionesMotores();
  const partes = await Promise.all(
    TABLAS.map(async ({ tabla, area, modulos }) => {
      const filas = await todasLasFilas(tabla, userId);
      if (!filas) return { calculos: [], fallo: area };
      const versiones = await hoy;
      const calculos = filas.map((f): Guardado => {
        const notas = objeto(f.notas), mod = modulos.find((m) => m.id === notas.modulo);
        const nombres = Object.fromEntries((mod?.fields ?? []).map((c) => [c.key, c.label]));
        const resultados = objeto(f.resultados);
        restaurarSupuestos(resultados, notas);
        return {
          id: f.id, tabla, area, nombre: f.nombre_proyecto, creado: f.created_at,
          modulo: mod?.label ?? "Cálculo", // un módulo retirado conserva su resultado
          entradas: objeto(f.entradas), resultados, nombres,
          informe: mod?.informe,
          version: estadoVersion(notas.version_motor, versiones?.[grupoMotor(tabla, String(notas.modulo))]),
          datos: [
            ...(Array.isArray(notas.datos) ? notas.datos.map((d) => ({ etiqueta: String(objeto(d).etiqueta ?? ""), valor: String(objeto(d).valor ?? "") })) : []),
            ...filasDeSupuestos(resultados, nombres),
            ...(supuestosDe(resultados).estado === "sin_cabecera" ? [{ etiqueta: "Supuestos del motor", valor: SUPUESTOS_SIN_REGISTRO }] : []),
          ],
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
