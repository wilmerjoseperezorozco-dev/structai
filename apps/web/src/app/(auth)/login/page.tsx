"use client";

import { Suspense, useState } from "react";
import { Loader2, MailCheck, Eye, EyeOff, Check } from "lucide-react";
import { supabase } from "@/lib/supabase";
import { mensajeErrorAuth, requisitosPassword, sugerirCorreo } from "@/lib/auth-errores";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { LogoSimbolo } from "@/components/Marca";

// Mensajes para ?error=... que llega desde /auth/callback cuando el enlace
// de confirmación/recuperación falla o expiró -- antes de esto, un enlace
// roto rebotaba en silencio a /login sin que el usuario supiera por qué.
const MENSAJE_ERROR_CALLBACK: Record<string, string> = {
  enlace_invalido: "El enlace no incluía la información esperada. Intenta de nuevo desde el correo.",
  enlace_expirado: "El enlace ya expiró o ya fue usado. Solicita uno nuevo.",
};

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginContent />
    </Suspense>
  );
}

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const errorCallback = searchParams.get("error");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(errorCallback ? MENSAJE_ERROR_CALLBACK[errorCallback] ?? "El enlace no es válido." : null);
  const [confirmacionPendiente, setConfirmacionPendiente] = useState(false);
  const [mode, setMode] = useState<"login" | "registro">("login");
  const [mostrarPassword, setMostrarPassword] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setConfirmacionPendiente(false);

    try {
      if (mode === "login") {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) throw error;
        router.push("/dashboard");
      } else {
        const { data, error } = await supabase.auth.signUp({
          email,
          password,
          // Debe apuntar a /auth/callback, NO directo a /dashboard — con
          // flowType=pkce (default de @supabase/ssr) el enlace del correo
          // llega como "?code=XXXX" y necesita exchangeCodeForSession()
          // antes de que exista una sesión real. Ver app/auth/callback/route.ts.
          options: { emailRedirectTo: `${window.location.origin}/auth/callback?next=/dashboard` },
        });
        if (error) throw error;
        if (!data.session) {
          // Confirmación por correo requerida — sin sesión activa todavía,
          // redirigir a /dashboard solo rebotaría de vuelta al guard de (app).
          setConfirmacionPendiente(true);
        } else {
          router.push("/dashboard");
        }
      }
    } catch (err: unknown) {
      setError(mensajeErrorAuth(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-screen overflow-y-auto bg-concrete-900 flex items-center justify-center px-4 py-8">
      <div className="w-full max-w-sm">

        {/* Logo */}
        <div className="text-center mb-8">
          <LogoSimbolo size={56} className="mx-auto mb-4" />
          <h1 className="text-2xl font-bold text-concrete-50">StructAI</h1>
          <p className="text-concrete-400 text-sm mt-1">
            Normativa · Precios · Sismo · Colombia
          </p>
        </div>

        {/* Form */}
        <div className="bg-concrete-800 border border-concrete-700 rounded-2xl p-6">
          <div className="flex mb-6 bg-concrete-900 rounded-xl p-1">
            {(["login", "registro"] as const).map((m) => (
              <button
                key={m}
                onClick={() => setMode(m)}
                className={`flex-1 py-2 text-sm font-medium rounded-lg transition ${
                  mode === m
                    ? "bg-brand-600 text-ink-950"
                    : "text-concrete-400 hover:text-concrete-200"
                }`}
              >
                {m === "login" ? "Ingresar" : "Registrarse"}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="correo" className="text-xs text-concrete-400 font-medium block mb-1.5">
                Correo electrónico
              </label>
              <input
                id="correo"
                autoComplete="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="ingeniero@email.com"
                className="w-full bg-concrete-900 border border-concrete-700 rounded-xl px-3 py-3 text-sm text-concrete-50 placeholder:text-concrete-600 outline-none focus:border-brand-500 transition"
              />
              {sugerirCorreo(email) && (
                <button
                  type="button"
                  onClick={() => setEmail(sugerirCorreo(email) as string)}
                  className="mt-1.5 text-xs text-brand-300 hover:text-brand-200 underline-offset-2 hover:underline"
                >
                  ¿Quisiste decir <b>{sugerirCorreo(email)}</b>?
                </button>
              )}
            </div>
            <div>
              <label htmlFor="clave" className="text-xs text-concrete-400 font-medium block mb-1.5">
                Contraseña
              </label>
              <div className="relative">
                <input
                  id="clave"
                  autoComplete={mode === "registro" ? "new-password" : "current-password"}
                  type={mostrarPassword ? "text" : "password"}
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full bg-concrete-900 border border-concrete-700 rounded-xl px-3 py-3 pr-11 text-sm text-concrete-50 placeholder:text-concrete-600 outline-none focus:border-brand-500 transition"
                />
                <button
                  type="button"
                  onClick={() => setMostrarPassword((v) => !v)}
                  aria-label={mostrarPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
                  aria-pressed={mostrarPassword}
                  className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-concrete-500 transition hover:text-concrete-200"
                >
                  {mostrarPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
              {mode === "registro" && (
                <ul className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1" aria-label="Requisitos de la contraseña">
                  {requisitosPassword(password).map((r) => (
                    <li key={r.texto} className={`flex items-center gap-1.5 text-[11px] ${r.ok ? "text-brand-300" : "text-concrete-500"}`}>
                      <Check size={11} className={r.ok ? "opacity-100" : "opacity-30"} />
                      {r.texto}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {error && (
              <p role="alert" className="text-xs text-red-800 bg-red-50 border border-red-300 rounded-xl px-3 py-2">
                {error}
              </p>
            )}

            {confirmacionPendiente && (
              <div className="flex items-start gap-2 text-xs text-brand-300 bg-brand-900/30 border border-brand-700/50 rounded-xl px-3 py-2.5">
                <MailCheck size={15} className="flex-shrink-0 mt-0.5" />
                <span>
                  Cuenta creada. Revisa <b>{email}</b> y confirma tu correo antes de ingresar.
                </span>
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-brand-600 hover:bg-brand-500 disabled:opacity-60 text-ink-950 font-semibold py-3 rounded-xl text-sm transition flex items-center justify-center gap-2"
            >
              {loading && <Loader2 size={15} className="animate-spin" />}
              {mode === "login" ? "Ingresar" : "Crear cuenta gratis"}
            </button>

            {mode === "login" && (
              <Link
                href="/recuperar"
                className="block text-center text-xs text-concrete-400 hover:text-brand-400 transition"
              >
                ¿Olvidaste tu contraseña?
              </Link>
            )}
          </form>
        </div>

        <p className="text-center text-xs text-concrete-500 mt-4">
          Al registrarte aceptas los{" "}
          <Link href="/terminos" className="text-brand-400 hover:underline">
            términos de uso
          </Link>{" "}
          y la{" "}
          <Link href="/privacidad" className="text-brand-400 hover:underline">
            política de privacidad
          </Link>{" "}
          · StructAI 2026
        </p>
      </div>
    </div>
  );
}
