"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { Loader2, Menu, Search } from "lucide-react";
import clsx from "clsx";
import type { Session } from "@supabase/supabase-js";
import { supabase } from "@/lib/supabase";
import { NAV_CELULAR, esRutaActiva, navPorSeccion } from "@/lib/navegacion";
import { Marca } from "@/components/Marca";
import PaletaComandos from "@/components/PaletaComandos";

const SECCIONES = navPorSeccion();

export default function CascaraApp({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [session, setSession] = useState<Session | null>(null);
  const [checking, setChecking] = useState(true);
  const [paleta, setPaleta] = useState(false);

  // Ctrl+K (Cmd+K en Mac) abre la paleta desde cualquier pantalla de la app.
  useEffect(() => {
    const teclas = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaleta((v) => !v);
      }
    };
    window.addEventListener("keydown", teclas);
    return () => window.removeEventListener("keydown", teclas);
  }, []);

  useEffect(() => {
    // Si la verificación falla (red, almacenamiento bloqueado) se manda a /login en vez de dejar el spinner fijo.
    supabase.auth
      .getSession()
      .then(({ data }) => {
        if (!data.session) {
          router.replace("/login");
          return;
        }
        setSession(data.session);
        setChecking(false);
      })
      .catch(() => router.replace("/login"));

    const { data: subscription } = supabase.auth.onAuthStateChange((_event, newSession) => {
      if (!newSession) {
        router.replace("/login");
        return;
      }
      setSession(newSession);
      setChecking(false);
    });

    return () => subscription.subscription.unsubscribe();
  }, [router]);

  if (checking || !session) {
    return (
      <div className="flex h-full min-h-screen items-center justify-center bg-concrete-900">
        <Loader2 size={22} className="animate-spin text-brand-400" />
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full min-h-screen bg-concrete-900">
      <div className="flex flex-1 min-h-0">
        {/* Escritorio: barra lateral por sección. En el celular se usa la barra inferior. */}
        <aside className="hidden md:flex w-56 shrink-0 flex-col gap-4 overflow-y-auto border-r border-concrete-800 px-3 py-4">
          <Link href="/dashboard" className="px-2" aria-label="StructAI, ir a Inicio">
            <Marca size={26} />
          </Link>
          <button
            type="button"
            onClick={() => setPaleta(true)}
            className="flex items-center gap-2 rounded-lg border border-concrete-700 px-2.5 py-1.5 text-left text-xs text-concrete-400 hover:border-concrete-500 hover:text-concrete-200"
          >
            <Search size={14} aria-hidden />
            <span className="flex-1">Buscar</span>
            <kbd className="rounded border border-concrete-700 px-1 text-[10px]">Ctrl K</kbd>
          </button>
          <nav aria-label="Secciones de la app" className="flex flex-col gap-4">
            {SECCIONES.map(({ seccion, items }) => (
              <div key={seccion ?? "inicio"} className="flex flex-col gap-0.5">
                {seccion && <p className="px-2 pb-1 text-[11px] font-medium text-concrete-500">{seccion}</p>}
                {items.map(({ href, label, icon: Icon }) => {
                  const active = esRutaActiva(href, pathname);
                  return (
                    <Link
                      key={href}
                      href={href}
                      aria-current={active ? "page" : undefined}
                      className={clsx(
                        "flex items-center gap-2.5 rounded-lg px-2 py-1.5 text-sm transition-colors",
                        active ? "bg-brand-900/60 text-brand-400" : "text-concrete-300 hover:bg-concrete-800 hover:text-concrete-100"
                      )}
                    >
                      <Icon size={16} aria-hidden />
                      {label}
                    </Link>
                  );
                })}
              </div>
            ))}
          </nav>
        </aside>

        <main className="flex-1 min-w-0 overflow-y-auto pb-20 md:pb-0">{children}</main>
      </div>

      <nav aria-label="Navegación principal" className="md:hidden fixed bottom-0 inset-x-0 z-20 flex border-t border-concrete-800 bg-concrete-900 pb-safe">
        {NAV_CELULAR.map(({ href, label, icon: Icon }) => {
          const active = esRutaActiva(href, pathname);
          return (
            <Link
              key={href}
              href={href}
              aria-current={active ? "page" : undefined}
              className={clsx(
                "flex-1 flex flex-col items-center justify-center gap-1 py-3 text-xs transition-colors",
                active ? "text-brand-400" : "text-concrete-500 hover:text-concrete-300"
              )}
            >
              <span className={clsx("p-1.5 rounded-xl transition-colors", active && "bg-brand-900/60")}>
                <Icon size={18} />
              </span>
              <span className="font-medium">{label}</span>
            </Link>
          );
        })}
        <button type="button" onClick={() => setPaleta(true)} className="flex-1 flex flex-col items-center justify-center gap-1 py-3 text-xs text-concrete-500">
          <span className="p-1.5"><Menu size={18} aria-hidden /></span>
          <span className="font-medium">Más</span>
        </button>
      </nav>

      <PaletaComandos abierta={paleta} cerrar={() => setPaleta(false)} />
    </div>
  );
}
