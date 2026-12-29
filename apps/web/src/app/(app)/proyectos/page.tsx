"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { FolderOpen, Loader2, AlertCircle } from "lucide-react";
import { supabase } from "@/lib/supabase";
import { formatCOP } from "@/lib/api";
import CalculoGuardado from "@/components/CalculoGuardado";
import { cargarGuardados, type Guardado } from "@/lib/guardados";

interface ApuCalculo {
  id: string;
  actividad_id: string;
  descripcion: string;
  precio_unitario: number;
  cantidad: number;
  proyecto_nombre: string | null;
  created_at: string;
}

// "Análisis de planos" (tabla plan_analyses) se quitó de esta página:
// auditoría 2026-08-02 confirmó que ningún endpoint del backend escribe en
// esa tabla — ni /detect (YOLO, sigue en modo stub) ni ningún otro, así que
// la sección quedaba siempre vacía y la llamada al empty-state ("Empieza
// desde Detección foto") prometía algo que esa función no produce. Cuando
// exista un análisis de planos real, se reactiva mostrando la tabla real
// detrás en vez de una promesa vacía.

const SIN_PROYECTO = "Sin proyecto";

interface Grupo {
  nombre: string;
  apus: ApuCalculo[];
  calculos: Guardado[];
  reciente: string;
}

/** Un proyecto reúne lo guardado con el mismo nombre, venga de APU o de cualquier panel. Los APU sin nombre van al final. */
function agrupar(apus: ApuCalculo[], calculos: Guardado[]): Grupo[] {
  const m = new Map<string, Grupo>();
  const de = (nombre: string | null, fecha: string) => {
    const k = nombre?.trim() || SIN_PROYECTO;
    const g = m.get(k) ?? { nombre: k, apus: [], calculos: [], reciente: fecha };
    if (fecha > g.reciente) g.reciente = fecha;
    m.set(k, g);
    return g;
  };
  for (const a of apus) de(a.proyecto_nombre, a.created_at).apus.push(a);
  for (const c of calculos) de(c.nombre, c.creado).calculos.push(c);
  return Array.from(m.values()).sort(
    (a, b) => Number(a.nombre === SIN_PROYECTO) - Number(b.nombre === SIN_PROYECTO) || b.reciente.localeCompare(a.reciente)
  );
}

export default function ProyectosPage() {
  const [apus, setApus] = useState<ApuCalculo[]>([]);
  const [calculos, setCalculos] = useState<Guardado[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        await cargar();
      } catch {
        if (!cancelled) {
          setError("No se pudieron cargar tus proyectos. Revisa tu conexión y recarga la página.");
          setLoading(false);
        }
      }
    }

    async function cargar() {
      const { data: session } = await supabase.auth.getSession();
      const userId = session.session?.user.id;
      // Bug real encontrado en el repaso general 2026-08-26: este early
      // return salía sin setLoading(false) — si la sesión expiraba justo
      // en este momento (el guard de (app)/cascara-app.tsx ya validó sesión al
      // entrar, pero puede vencer mientras el usuario navega), el spinner
      // "Cargando proyectos..." quedaba pegado para siempre.
      if (!userId) {
        if (!cancelled) {
          setError("Tu sesión expiró. Vuelve a iniciar sesión para ver tus proyectos.");
          setLoading(false);
        }
        return;
      }

      const [{ data, error: apuError }, guardados] = await Promise.all([
        supabase
          .from("apu_calculations")
          .select("id, actividad_id, descripcion, precio_unitario, cantidad, proyecto_nombre, created_at")
          .eq("user_id", userId)
          .order("created_at", { ascending: false }),
        cargarGuardados(userId),
      ]);

      if (cancelled) return;

      setApus(data ?? []);
      setCalculos(guardados.calculos);
      // Lo que sí cargó se muestra; de lo que falló se dice el nombre, para que nadie crea que se perdió.
      const fallaron = [...(apuError ? ["APU"] : []), ...guardados.fallaron];
      if (fallaron.length) setError(`No se pudo cargar: ${fallaron.join(", ")}. Lo guardado sigue ahí; recarga la página.`);
      setLoading(false);
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const vacio = !loading && !error && apus.length === 0 && calculos.length === 0;
  const grupos = agrupar(apus, calculos);

  return (
    <div className="flex flex-col gap-6 px-4 py-6 lg:px-8">
      <div>
        <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">Mis proyectos</h1>
        <p className="mt-1 text-sm text-concrete-400">Tus APU y los cálculos que guardaste, agrupados por proyecto</p>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-10 gap-2 text-brand-400">
          <Loader2 size={18} className="animate-spin" />
          <span className="text-sm">Cargando proyectos…</span>
        </div>
      )}

      {error && (
        <div role="alert" className="flex items-center gap-2 text-xs text-red-800 bg-red-50 border border-red-300 rounded-xl px-3 py-2">
          <AlertCircle size={14} /> {error}
        </div>
      )}

      {vacio && (
        <div className="max-w-md rounded-xl border border-concrete-700 p-6">
          <FolderOpen size={22} className="text-navy-500" aria-hidden />
          <p className="mt-3 text-base font-semibold text-concrete-50">Todavía no has guardado nada</p>
          <p className="mt-1 text-sm text-concrete-400">Calcula un APU o guarda el resultado de cualquier módulo, con el nombre de tu proyecto, y aparecerá aquí.</p>
          <Link href="/apu" className="mt-4 inline-flex min-h-11 items-center rounded-xl bg-bronze-500 px-5 text-sm font-semibold text-white transition hover:bg-bronze-600">
            Calcular mi primer APU
          </Link>
        </div>
      )}

      {grupos.map(({ nombre: proyecto, apus: filas, calculos: suyos }) => (
        <section key={proyecto} className="space-y-2" aria-label={proyecto}>
          <div className="flex items-baseline justify-between gap-2">
            <h2 className="text-base font-semibold text-navy-700">{proyecto}</h2>
            {filas.length > 0 && (
              <p className="shrink-0 text-xs text-concrete-400 tabular-nums">
                {filas.length} APU, total {formatCOP(filas.reduce((t, a) => t + a.precio_unitario * a.cantidad, 0))}
              </p>
            )}
          </div>
          {suyos.map((c) => (
            <CalculoGuardado key={c.id} c={c} onBorrado={() => setCalculos((v) => v.filter((x) => x.id !== c.id))} />
          ))}
          {filas.map((a) => (
            <div key={a.id} className="bg-concrete-800 border border-concrete-700 rounded-xl p-3">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-xs font-mono text-brand-300">{a.actividad_id}</p>
                  <p className="text-sm text-concrete-100 leading-snug">{a.descripcion}</p>
                </div>
                <div className="text-right flex-shrink-0">
                  <p className="text-sm font-bold text-concrete-50 tabular-nums">{formatCOP(a.precio_unitario)}</p>
                  <p className="text-xs text-concrete-500 tabular-nums">× {a.cantidad}</p>
                </div>
              </div>
            </div>
          ))}
        </section>
      ))}
    </div>
  );
}
