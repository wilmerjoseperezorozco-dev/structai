"use client";

import { useState, useEffect, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import {
  MessageSquare,
  Scan,
  Calculator,
  LayoutDashboard,
  Loader2,
} from "lucide-react";
import clsx from "clsx";
import dynamic from "next/dynamic";
import { supabase } from "@/lib/supabase";
import CascaraApp from "@/app/(app)/cascara-app";
import { Hero } from "@/components/Hero";
import { Marca, EnlacesProyecto } from "@/components/Marca";

// Lazy-load panels (evita SSR de componentes client-only)
const Chat         = dynamic(() => import("@/components/Chat"),         { ssr: false });
const DetectUpload = dynamic(() => import("@/components/DetectUpload"), { ssr: false });
const APUPanel     = dynamic(() => import("@/components/APUPanel"),     { ssr: false });

// ── Tabs ─────────────────────────────────────────────────────────────────────

type Tab = "chat" | "detect" | "apu";

const TABS: { id: Tab; label: string; icon: React.ReactNode }[] = [
  { id: "chat",   label: "Pregunta",       icon: <MessageSquare size={16} aria-hidden /> },
  { id: "detect", label: "Analizar foto",  icon: <Scan size={16} aria-hidden /> },
  { id: "apu",    label: "Catálogo APU",   icon: <Calculator size={16} aria-hidden /> },
];

// ── Página principal ──────────────────────────────────────────────────────────

const VALID_TABS: Tab[] = ["chat", "detect", "apu"];

export default function Home() {
  return (
    <Suspense fallback={<div className="h-full bg-concrete-900" />}>
      <HomeContent />
    </Suspense>
  );
}

function HomeContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const tabParam = searchParams.get("tab");
  const tab: Tab = VALID_TABS.includes(tabParam as Tab) ? (tabParam as Tab) : "chat";

  const [hasSession, setHasSession] = useState(false);
  const [checkingSession, setCheckingSession] = useState(true);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      setHasSession(!!data.session);
      setCheckingSession(false);
    });
  }, []);

  // Mientras se resuelve la sesión (async) no se puede saber todavía si
  // corresponde mostrar el Hero o la app de tabs — mostrar cualquiera de
  // los dos a ciegas causaba un flash real: el Hero aparecía primero y
  // saltaba a la app en cuanto getSession() resolvía para un usuario ya
  // logueado. Mismo patrón que (app)/cascara-app.tsx: un estado neutral
  // mientras se verifica, nunca contenido que después se descarta.
  if (checkingSession) {
    return (
      <div className="flex h-full items-center justify-center bg-concrete-900">
        <Loader2 size={22} className="animate-spin text-brand-400" />
      </div>
    );
  }

  // Landing (hero) para visitantes sin sesión que llegan a "/" sin un tab
  // explícito. Enlaces existentes como "/?tab=chat" (desde /dashboard) y
  // cualquier usuario ya autenticado siguen viendo la app de tabs de siempre
  // — el hero no reemplaza ese flujo, solo cubre la primera impresión.
  if (!hasSession && !tabParam) {
    return <Hero />;
  }

  // La pestaña vive en la dirección y se cambia sin pedir nada al servidor, para que funcione con mala señal. APU tiene su propia pantalla en el menú.
  const pestanas = TABS.filter((t) => !hasSession || t.id !== "apu" || tab === "apu");
  const contenido = (
    <div className="flex h-full flex-col">
      <nav aria-label="Chat y fotos" className="flex shrink-0 gap-1 border-b border-concrete-800 px-3 py-2">
        {pestanas.map((t) => (
          <button
            key={t.id}
            type="button"
            aria-current={tab === t.id ? "page" : undefined}
            onClick={() => window.history.replaceState(null, "", `/?tab=${t.id}`)}
            className={clsx(
              "flex min-h-10 items-center gap-2 rounded-lg px-3 text-sm font-medium transition-colors",
              tab === t.id ? "bg-brand-900/60 text-brand-400" : "text-concrete-400 hover:bg-concrete-800 hover:text-concrete-200"
            )}
          >
            {t.icon} {t.label}
          </button>
        ))}
      </nav>
      <div className="mx-auto min-h-0 w-full max-w-4xl flex-1">
        <div className={clsx("h-full", tab !== "chat"   && "hidden")}><Chat /></div>
        <div className={clsx("h-full", tab !== "detect" && "hidden")}><DetectUpload /></div>
        <div className={clsx("h-full", tab !== "apu"    && "hidden")}><APUPanel /></div>
      </div>
    </div>
  );
  if (hasSession) return <CascaraApp><h1 className="sr-only">Chat normativo</h1>{contenido}</CascaraApp>;

  return (
    <div className="flex h-full flex-col bg-concrete-900">
      <header className="flex items-center gap-3 border-b border-concrete-800 px-4 py-3">
        <h1 className="min-w-0 flex-1"><Marca size={28} /></h1>
        <div className="hidden sm:block"><EnlacesProyecto compacto /></div>
        <button
          onClick={() => router.push("/login")}
          className="flex flex-shrink-0 items-center gap-1.5 rounded-lg border border-concrete-700 px-2.5 py-1.5 text-xs text-concrete-400 transition hover:border-brand-600 hover:text-brand-300"
        >
          <LayoutDashboard size={13} />
          Ingresar
        </button>
      </header>
      <main className="min-h-0 flex-1">{contenido}</main>
    </div>
  );
}
