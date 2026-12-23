"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { FolderOpen, Calculator, Loader2, AlertCircle } from "lucide-react";
import { supabase } from "@/lib/supabase";
import { formatCOP } from "@/lib/api";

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

export default function ProyectosPage() {
  const [apus, setApus] = useState<ApuCalculo[]>([]);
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

      const { data, error: apuError } = await supabase
        .from("apu_calculations")
        .select("id, actividad_id, descripcion, precio_unitario, cantidad, proyecto_nombre, created_at")
        .eq("user_id", userId)
        .order("created_at", { ascending: false });

      if (cancelled) return;

      if (apuError) {
        setError(apuError.message);
      } else {
        setApus(data ?? []);
      }
      setLoading(false);
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const vacio = !loading && !error && apus.length === 0;

  // Agrupa por nombre de proyecto, en el orden del APU más reciente de cada uno; los que no tienen nombre (por
  // ejemplo, los del lote Excel) van juntos al final.
  const SIN_PROYECTO = "Sin proyecto";
  const grupos = Array.from(
    apus.reduce((m, a) => {
      const k = a.proyecto_nombre?.trim() || SIN_PROYECTO;
      m.set(k, [...(m.get(k) ?? []), a]);
      return m;
    }, new Map<string, ApuCalculo[]>())
  ).sort(([a], [b]) => (a === SIN_PROYECTO ? 1 : 0) - (b === SIN_PROYECTO ? 1 : 0));

  return (
    <div className="flex flex-col gap-6 px-4 py-6 lg:px-8">
      <div>
        <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">Mis proyectos</h1>
        <p className="mt-1 text-sm text-concrete-400">APU guardados, agrupados por proyecto</p>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-10 gap-2 text-brand-400">
          <Loader2 size={18} className="animate-spin" />
          <span className="text-sm">Cargando proyectos…</span>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 text-xs text-red-800 bg-red-50 border border-red-300 rounded-xl px-3 py-2">
          <AlertCircle size={14} /> {error}
        </div>
      )}

      {vacio && (
        <div className="max-w-md rounded-xl border border-concrete-700 p-6">
          <FolderOpen size={22} className="text-navy-500" aria-hidden />
          <p className="mt-3 text-base font-semibold text-concrete-50">Todavía no tienes APU calculados</p>
          <p className="mt-1 text-sm text-concrete-400">Calcula uno, ponle el nombre de tu proyecto y aparecerá aquí.</p>
          <Link href="/apu" className="mt-4 inline-flex min-h-11 items-center rounded-xl bg-bronze-500 px-5 text-sm font-semibold text-white transition hover:bg-bronze-600">
            Calcular mi primer APU
          </Link>
        </div>
      )}

      {grupos.map(([proyecto, filas]) => (
        <section key={proyecto} className="space-y-2" aria-label={proyecto}>
          <div className="flex items-baseline justify-between gap-2">
            <p className="text-xs font-semibold text-brand-400 uppercase tracking-wide">{proyecto}</p>
            <p className="text-xs text-concrete-400 tabular-nums">
              {filas.length} APU · total {formatCOP(filas.reduce((t, a) => t + a.precio_unitario * a.cantidad, 0))}
            </p>
          </div>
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
