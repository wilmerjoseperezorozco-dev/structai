"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { User, LogOut, Loader2, Crown, AlertCircle, ChevronRight, Settings, LifeBuoy, Code2 } from "lucide-react";
import { supabase } from "@/lib/supabase";
import { COBROS_ACTIVOS, PLANES, formatCOP, planVigente } from "@/lib/freemium";

interface Perfil {
  email: string;
  nombre: string | null;
  empresa: string | null;
  ciudad: string | null;
  plan: string;
  /** Fin del período pagado; no existe hasta aplicar la migración de pagos, y null = no vence. */
  plan_vence?: string | null;
}

const PLAN_LABEL: Record<string, string> = {
  free: "Gratis",
  pro: "Pro",
  enterprise: "Enterprise",
};

export default function PerfilPage() {
  const router = useRouter();
  const [perfil, setPerfil] = useState<Perfil | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [signingOut, setSigningOut] = useState(false);
  // Consultas del mes contadas igual que la API (filas de consultas_history desde el día 1 en UTC). La columna
  // profiles.consultas_mes no se actualiza y mostraba siempre 0.
  const [consultasMes, setConsultasMes] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        await cargar();
      } catch {
        if (!cancelled) {
          setError("No se pudo verificar tu sesión. Recarga la página o vuelve a iniciar sesión.");
          setLoading(false);
        }
      }
    }

    async function cargar() {
      const { data: session } = await supabase.auth.getSession();
      const user = session.session?.user;
      // Bug real encontrado en el repaso general 2026-08-26: este early
      // return salía sin setLoading(false) — si la sesión expiraba justo
      // en este momento, el spinner "Cargando perfil..." quedaba pegado
      // para siempre (mismo patrón corregido en proyectos/page.tsx).
      if (!user) {
        if (!cancelled) {
          setError("Tu sesión expiró. Vuelve a iniciar sesión para ver tu perfil.");
          setLoading(false);
        }
        return;
      }

      const { data, error: perfilError } = await supabase
        .from("profiles")
        .select("*")
        .eq("id", user.id)
        .maybeSingle();

      const ahora = new Date();
      const inicioMes = new Date(Date.UTC(ahora.getUTCFullYear(), ahora.getUTCMonth(), 1)).toISOString();
      const { count } = await supabase
        .from("consultas_history")
        .select("id", { count: "exact", head: true })
        .eq("user_id", user.id)
        .gte("created_at", inicioMes);

      if (cancelled) return;
      setConsultasMes(count ?? null);

      // Bug real encontrado el mismo día: antes se descartaba `error` de la
      // respuesta y siempre caía en silencio al perfil "free" por defecto,
      // sin avisar que la consulta había fallado de verdad (ej. RLS,
      // Supabase caído) — indistinguible de un usuario nuevo legítimo sin
      // fila en profiles todavía.
      if (perfilError) {
        setError("No se pudo cargar tu perfil completo — mostrando datos básicos.");
      }

      setPerfil(
        data ? { ...data, plan: planVigente(data) } : {
          email: user.email ?? "",
          nombre: null,
          empresa: null,
          ciudad: null,
          plan: "free",
        }
      );
      setLoading(false);
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  // Solo redirige si el cierre de sesión se confirmó; si falla, lo dice y deja reintentar.
  const handleLogout = async () => {
    setSigningOut(true);
    setError(null);
    try {
      const { error: salirError } = await supabase.auth.signOut();
      if (salirError) throw salirError;
      router.replace("/login");
    } catch {
      setError("No se pudo cerrar la sesión. Revisa tu conexión e inténtalo de nuevo.");
      setSigningOut(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16 gap-2 text-brand-400">
        <Loader2 size={18} className="animate-spin" />
        <span className="text-sm">Cargando perfil…</span>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 px-4 py-6">
      <div className="flex items-center gap-4">
        <div className="w-14 h-14 rounded-2xl bg-brand-600 flex items-center justify-center flex-shrink-0">
          <User size={26} className="text-ink-950" />
        </div>
        <div className="min-w-0">
          <h2 className="text-lg font-bold text-concrete-50 truncate">{perfil?.nombre || perfil?.email}</h2>
          <p className="text-xs text-concrete-400 truncate">{perfil?.email}</p>
        </div>
      </div>

      {error && (
        <p role="alert" className="rounded-xl border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-800">
          {error}
        </p>
      )}

      <div className="bg-concrete-800 border border-concrete-700 rounded-2xl p-4 space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-xs text-concrete-400">Plan</span>
          <span className="flex items-center gap-1.5 text-sm font-semibold text-concrete-50">
            {perfil?.plan !== "free" && <Crown size={14} className="text-brand-400" />}
            {PLAN_LABEL[perfil?.plan ?? "free"]}
          </span>
        </div>
        {perfil?.plan === "pro" && perfil.plan_vence && (
          <div className="flex items-center justify-between">
            <span className="text-xs text-concrete-400">Vence</span>
            <span className="text-sm text-concrete-200">
              {new Date(perfil.plan_vence).toLocaleDateString("es-CO", { dateStyle: "long" })}
              {COBROS_ACTIVOS && (
                <>
                  {" · "}
                  <Link href="/pricing" className="text-brand-400 underline underline-offset-2">Agregar días</Link>
                </>
              )}
            </span>
          </div>
        )}
        <div className="flex items-center justify-between">
          <span className="text-xs text-concrete-400">Consultas este mes</span>
          <span className="text-sm text-concrete-200 tabular-nums">
            {consultasMes === null
              ? "—"
              : perfil?.plan === "enterprise"
                ? consultasMes
                : `${consultasMes} de ${PLANES[perfil?.plan === "pro" ? "pro" : "free"].consultas_por_mes}`}
          </span>
        </div>
        {perfil?.empresa && (
          <div className="flex items-center justify-between">
            <span className="text-xs text-concrete-400">Empresa</span>
            <span className="text-sm text-concrete-200">{perfil.empresa}</span>
          </div>
        )}
        {perfil?.ciudad && (
          <div className="flex items-center justify-between">
            <span className="text-xs text-concrete-400">Ciudad</span>
            <span className="text-sm text-concrete-200">{perfil.ciudad}</span>
          </div>
        )}
      </div>

      {COBROS_ACTIVOS && perfil?.plan === "free" && (
        <a
          href="/pricing"
          className="block w-full text-center bg-brand-600 hover:bg-brand-500 text-ink-950 text-sm font-semibold py-3 rounded-xl transition"
        >
          Activa Pro: {formatCOP(PLANES.pro.precio_mes)} por 30 días
        </a>
      )}

      <nav aria-label="Cuenta" className="overflow-hidden rounded-2xl border border-concrete-700 bg-concrete-800">
        {[
          { href: "/ajustes", label: "Ajustes", detalle: "Datos, contraseña y uso del mes", Icono: Settings },
          { href: "/ayuda", label: "Ayuda", detalle: "Soporte y reportar un resultado", Icono: LifeBuoy },
          { href: "/desarrolladores", label: "API", detalle: "Ejemplos para usarlo desde tu código", Icono: Code2 },
        ].map(({ href, label, detalle, Icono }) => (
          <Link
            key={href}
            href={href}
            className="flex items-center gap-3 border-b border-concrete-700 px-4 py-3 last:border-b-0 hover:bg-concrete-700/40"
          >
            <Icono size={16} className="text-concrete-400" aria-hidden />
            <span className="min-w-0 flex-1">
              <span className="block text-sm text-concrete-100">{label}</span>
              <span className="block text-xs text-concrete-500">{detalle}</span>
            </span>
            <ChevronRight size={16} className="text-concrete-500" aria-hidden />
          </Link>
        ))}
      </nav>

      <button
        onClick={handleLogout}
        disabled={signingOut}
        className="flex items-center justify-center gap-2 w-full border border-concrete-700 hover:border-red-300 text-concrete-400 hover:text-red-800 text-sm font-medium py-3 rounded-xl transition disabled:opacity-60"
      >
        {signingOut ? <Loader2 size={15} className="animate-spin" /> : <LogOut size={15} />}
        Cerrar sesión
      </button>
    </div>
  );
}
