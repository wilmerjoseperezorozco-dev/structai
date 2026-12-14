"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Check, Loader2, Settings } from "lucide-react";
import { supabase } from "@/lib/supabase";
import { PLANES } from "@/lib/freemium";
import type { UserPlan } from "@/lib/supabase";

// Ajustes de la cuenta (#210): datos editables, contraseña y uso del mes. La base solo deja al usuario cambiar
// nombre, empresa y ciudad de su propio perfil; el plan lo cambia el pago, nunca esta pantalla.

interface Datos {
  nombre: string;
  empresa: string;
  ciudad: string;
}

interface Uso {
  consultas: number | null;
  apu: number | null;
}

const MIN_CONTRASENA = 8;
const MAX_TEXTO = 120;
const CORREO = "ventas@structai.online";

function inicioMesUTC(): string {
  const ahora = new Date();
  return new Date(Date.UTC(ahora.getUTCFullYear(), ahora.getUTCMonth(), 1)).toISOString();
}

function Tarjeta({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  return (
    <section className="space-y-4 rounded-2xl border border-concrete-700 bg-concrete-800 p-4">
      <h2 className="text-sm font-semibold text-concrete-50">{titulo}</h2>
      {children}
    </section>
  );
}

function Campo({
  id,
  etiqueta,
  ...props
}: { id: string; etiqueta: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="text-xs text-concrete-400">
        {etiqueta}
      </label>
      <input
        id={id}
        {...props}
        className="w-full rounded-lg border border-concrete-700 bg-concrete-900 px-3 py-2 text-sm text-concrete-50 outline-none focus:border-brand-500"
      />
    </div>
  );
}

function Medidor({ etiqueta, usados, limite }: { etiqueta: string; usados: number | null; limite: number }) {
  const ilimitado = limite === Infinity;
  const pct = usados === null || ilimitado ? 0 : Math.min(100, (usados / limite) * 100);
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between text-xs">
        <span className="text-concrete-300">{etiqueta}</span>
        <span className="tabular-nums text-concrete-400">
          {usados === null ? "sin dato" : ilimitado ? `${usados} · sin tope` : `${usados} de ${limite}`}
        </span>
      </div>
      {!ilimitado && (
        <div
          className="h-1.5 overflow-hidden rounded-full bg-concrete-700"
          role="meter"
          aria-label={etiqueta}
          aria-valuemin={0}
          aria-valuemax={limite}
          aria-valuenow={usados ?? 0}
        >
          <div className={pct >= 100 ? "h-full bg-red-500" : "h-full bg-brand-500"} style={{ width: `${pct}%` }} />
        </div>
      )}
    </div>
  );
}

export default function AjustesPage() {
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [userId, setUserId] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [plan, setPlan] = useState<UserPlan>("free");
  const [datos, setDatos] = useState<Datos>({ nombre: "", empresa: "", ciudad: "" });
  const [guardados, setGuardados] = useState<Datos>({ nombre: "", empresa: "", ciudad: "" });
  const [uso, setUso] = useState<Uso>({ consultas: null, apu: null });

  const [guardando, setGuardando] = useState(false);
  const [msgDatos, setMsgDatos] = useState<{ ok: boolean; texto: string } | null>(null);

  const [clave, setClave] = useState("");
  const [clave2, setClave2] = useState("");
  const [cambiando, setCambiando] = useState(false);
  const [msgClave, setMsgClave] = useState<{ ok: boolean; texto: string } | null>(null);

  useEffect(() => {
    let cancelado = false;
    (async () => {
      try {
        const { data: sesion } = await supabase.auth.getSession();
        const user = sesion.session?.user;
        if (!user) {
          if (!cancelado) setError("Tu sesión expiró. Vuelve a iniciar sesión.");
          return;
        }
        const desde = inicioMesUTC();
        const [perfil, consultas, apu] = await Promise.all([
          supabase.from("profiles").select("nombre, empresa, ciudad, plan").eq("id", user.id).maybeSingle(),
          supabase.from("consultas_history").select("id", { count: "exact", head: true }).eq("user_id", user.id).gte("created_at", desde),
          supabase.from("apu_calculations").select("id", { count: "exact", head: true }).eq("user_id", user.id).gte("created_at", desde),
        ]);
        if (cancelado) return;
        setUserId(user.id);
        setEmail(user.email ?? "");
        if (perfil.error) setError("No se pudieron cargar tus datos. Recarga la página.");
        const d: Datos = {
          nombre: perfil.data?.nombre ?? "",
          empresa: perfil.data?.empresa ?? "",
          ciudad: perfil.data?.ciudad ?? "",
        };
        setDatos(d);
        setGuardados(d);
        const p = perfil.data?.plan;
        setPlan(p === "pro" || p === "enterprise" ? p : "free");
        setUso({ consultas: consultas.error ? null : consultas.count ?? 0, apu: apu.error ? null : apu.count ?? 0 });
      } catch {
        if (!cancelado) setError("No se pudo verificar tu sesión. Recarga la página.");
      } finally {
        if (!cancelado) setCargando(false);
      }
    })();
    return () => {
      cancelado = true;
    };
  }, []);

  const cambiado = (Object.keys(datos) as (keyof Datos)[]).some((k) => datos[k].trim() !== guardados[k].trim());

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!userId) return;
    setGuardando(true);
    setMsgDatos(null);
    const limpio: Datos = { nombre: datos.nombre.trim(), empresa: datos.empresa.trim(), ciudad: datos.ciudad.trim() };
    const { data, error: err } = await supabase
      .from("profiles")
      .update({ nombre: limpio.nombre || null, empresa: limpio.empresa || null, ciudad: limpio.ciudad || null })
      .eq("id", userId)
      .select("id");
    setGuardando(false);
    if (err || !data || data.length === 0) {
      setMsgDatos({ ok: false, texto: "No se guardaron los cambios. Revisa tu conexión e inténtalo de nuevo." });
      return;
    }
    setDatos(limpio);
    setGuardados(limpio);
    setMsgDatos({ ok: true, texto: "Cambios guardados." });
  };

  const errorClave =
    clave.length > 0 && clave.length < MIN_CONTRASENA
      ? `Usa al menos ${MIN_CONTRASENA} caracteres.`
      : clave2.length > 0 && clave !== clave2
        ? "Las dos contraseñas no coinciden."
        : null;

  const cambiarClave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (errorClave || clave.length < MIN_CONTRASENA || clave !== clave2) return;
    setCambiando(true);
    setMsgClave(null);
    const { error: err } = await supabase.auth.updateUser({ password: clave });
    setCambiando(false);
    if (err) {
      setMsgClave({
        ok: false,
        texto: /reauthentic|recent/i.test(err.message)
          ? "Por seguridad, cierra sesión, vuelve a entrar y cambia la contraseña enseguida."
          : /different|same/i.test(err.message)
            ? "La nueva contraseña debe ser distinta de la actual."
            : "No se pudo cambiar la contraseña. Inténtalo de nuevo.",
      });
      return;
    }
    setClave("");
    setClave2("");
    setMsgClave({ ok: true, texto: "Contraseña cambiada. Úsala la próxima vez que inicies sesión." });
  };

  if (cargando) {
    return (
      <div className="flex items-center justify-center gap-2 py-16 text-brand-400">
        <Loader2 size={18} className="animate-spin" aria-hidden />
        <span className="text-sm">Cargando ajustes…</span>
      </div>
    );
  }

  const limites = PLANES[plan];

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 px-4 py-6">
      <div className="flex items-center gap-4">
        <div className="flex h-14 w-14 flex-shrink-0 items-center justify-center rounded-2xl bg-brand-600">
          <Settings size={26} className="text-ink-950" aria-hidden />
        </div>
        <div className="min-w-0">
          <h1 className="text-lg font-bold text-concrete-50">Ajustes</h1>
          <p className="truncate text-xs text-concrete-400">{email}</p>
        </div>
      </div>

      {error && (
        <p role="alert" className="rounded-xl border border-red-800 bg-red-950/40 px-3 py-2 text-xs text-red-300">
          {error}
        </p>
      )}

      <Tarjeta titulo={`Uso de este mes · plan ${limites.nombre}`}>
        <Medidor etiqueta="Consultas al chat" usados={uso.consultas} limite={limites.consultas_por_mes} />
        <Medidor etiqueta="APU calculados" usados={uso.apu} limite={limites.apu_por_mes} />
        <p className="text-xs text-concrete-500">
          Según tu historial; el conteo vuelve a cero el primer día de cada mes.
          {plan === "free" && (
            <>
              {" "}
              <Link href="/pricing" className="text-brand-400 hover:underline">
                Ver el plan Pro
              </Link>
              .
            </>
          )}
        </p>
      </Tarjeta>

      <Tarjeta titulo="Tus datos">
        <form onSubmit={guardar} className="space-y-3">
          <Campo id="nombre" etiqueta="Nombre" value={datos.nombre} maxLength={MAX_TEXTO} autoComplete="name"
            onChange={(e) => setDatos({ ...datos, nombre: e.target.value })} />
          <Campo id="empresa" etiqueta="Empresa o universidad" value={datos.empresa} maxLength={MAX_TEXTO} autoComplete="organization"
            onChange={(e) => setDatos({ ...datos, empresa: e.target.value })} />
          <Campo id="ciudad" etiqueta="Ciudad" value={datos.ciudad} maxLength={MAX_TEXTO} autoComplete="address-level2"
            onChange={(e) => setDatos({ ...datos, ciudad: e.target.value })} />
          <div className="flex items-center gap-3">
            <button
              type="submit"
              disabled={!cambiado || guardando || !userId}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3 py-2 text-xs font-semibold text-ink-950 hover:bg-brand-500 disabled:opacity-50"
            >
              {guardando && <Loader2 size={14} className="animate-spin" aria-hidden />}
              Guardar cambios
            </button>
            {msgDatos && (
              <p role="status" className={msgDatos.ok ? "flex items-center gap-1 text-xs text-brand-400" : "text-xs text-red-300"}>
                {msgDatos.ok && <Check size={14} aria-hidden />}
                {msgDatos.texto}
              </p>
            )}
          </div>
        </form>
      </Tarjeta>

      <Tarjeta titulo="Contraseña">
        <form onSubmit={cambiarClave} className="space-y-3">
          <Campo id="clave" etiqueta="Nueva contraseña" type="password" value={clave} autoComplete="new-password"
            minLength={MIN_CONTRASENA} onChange={(e) => setClave(e.target.value)} aria-invalid={errorClave ? true : undefined} />
          <Campo id="clave2" etiqueta="Repite la nueva contraseña" type="password" value={clave2} autoComplete="new-password"
            onChange={(e) => setClave2(e.target.value)} aria-invalid={errorClave ? true : undefined} />
          {errorClave && <p className="text-xs text-red-300">{errorClave}</p>}
          <div className="flex items-center gap-3">
            <button
              type="submit"
              disabled={cambiando || !!errorClave || clave.length < MIN_CONTRASENA || clave !== clave2}
              className="inline-flex items-center gap-2 rounded-lg border border-concrete-600 px-3 py-2 text-xs font-semibold text-concrete-100 hover:border-concrete-400 disabled:opacity-50"
            >
              {cambiando && <Loader2 size={14} className="animate-spin" aria-hidden />}
              Cambiar contraseña
            </button>
            {msgClave && (
              <p role="status" className={msgClave.ok ? "flex items-center gap-1 text-xs text-brand-400" : "text-xs text-red-300"}>
                {msgClave.ok && <Check size={14} aria-hidden />}
                {msgClave.texto}
              </p>
            )}
          </div>
        </form>
      </Tarjeta>

      <Tarjeta titulo="Tus datos personales">
        <p className="text-xs text-concrete-400">
          Puedes pedir una copia de tus datos, corregirlos o borrar la cuenta con todo su historial. Escríbenos desde el
          correo de tu cuenta a{" "}
          <a
            href={`mailto:${CORREO}?subject=${encodeURIComponent("Solicitud sobre mis datos personales")}`}
            className="text-brand-400 hover:underline"
          >
            {CORREO}
          </a>{" "}
          y di qué necesitas. Tus derechos están en la{" "}
          <Link href="/privacidad" className="text-brand-400 hover:underline">
            política de privacidad
          </Link>
          .
        </p>
      </Tarjeta>
    </div>
  );
}
