"use client";

import { useState, useEffect, useLayoutEffect, useSyncExternalStore, Suspense } from "react";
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

// La portada va en el HTML que manda el servidor: es lo que leen los buscadores y lo primero que ve quien llega. Antes
// llegaba solo un indicador de carga, porque la página esperaba a saber si había sesión. A quien sí puede tenerla (cookie
// de Supabase) o llega con ?tab= no se le debe mostrar la portada ni un instante: AVISO_APP corre antes de pintar y
// globals.css la oculta mientras React decide.
const COOKIE_SESION = /(?:^|; )sb-[^=]+-auth-token(?:\.\d+)?=/;
const AVISO_APP = `if(${COOKIE_SESION}.test(document.cookie)||/[?&]tab=/.test(location.search))document.documentElement.dataset.app="1"`;

const sinSuscripcion = () => () => {};
const puedeTenerSesion = () => COOKIE_SESION.test(document.cookie);

/** Lee ?tab= aparte: useSearchParams obliga a dibujar en el navegador todo lo que haya dentro de su Suspense. */
function LeerTab({ alCambiar }: { alCambiar: (tab: string | null) => void }) {
  const tab = useSearchParams().get("tab");
  useLayoutEffect(() => alCambiar(tab), [tab, alCambiar]);
  return null;
}

export default function Home() {
  const router = useRouter();
  const [tabParam, setTabParam] = useState<string | null>(null);
  const conCookie = useSyncExternalStore(sinSuscripcion, puedeTenerSesion, () => false);
  const tab: Tab = VALID_TABS.includes(tabParam as Tab) ? (tabParam as Tab) : "chat";

  const [hasSession, setHasSession] = useState(false);
  const [checkingSession, setCheckingSession] = useState(true);

  useEffect(() => {
    supabase.auth
      .getSession()
      .then(({ data }) => setHasSession(!!data.session))
      .catch(() => setHasSession(false))
      .finally(() => setCheckingSession(false));
  }, []);

  // Ya se sabe qué mostrar: se quita la marca para que la portada vuelva a verse si la sesión estaba vencida.
  useEffect(() => {
    if (!checkingSession) delete document.documentElement.dataset.app;
  }, [checkingSession]);

  const leerTab = (
    <Suspense fallback={null}>
      <LeerTab alCambiar={setTabParam} />
    </Suspense>
  );

  // Mientras se resuelve la sesión (async), quien trae cookie de sesión o un
  // tab ve un estado neutral: mostrarle el Hero causaba un flash real que
  // saltaba a la app en cuanto getSession() resolvía. Sin cookie no puede
  // haber sesión, así que el visitante nuevo ve la portada desde el principio.
  if (checkingSession && (conCookie || tabParam)) {
    return (
      <>
        {leerTab}
        <div className="flex h-full items-center justify-center bg-concrete-900">
          <Loader2 size={22} className="animate-spin text-brand-400" />
        </div>
      </>
    );
  }

  // Landing (hero) para visitantes sin sesión que llegan a "/" sin un tab
  // explícito. Enlaces existentes como "/?tab=chat" (desde /dashboard) y
  // cualquier usuario ya autenticado siguen viendo la app de tabs de siempre
  // — el hero no reemplaza ese flujo, solo cubre la primera impresión.
  if (!hasSession && !tabParam) {
    return (
      <>
        {leerTab}
        {/* Contenido fijo de este archivo, sin datos de nadie. */}
        <script dangerouslySetInnerHTML={{ __html: AVISO_APP }} />
        <div className="portada-visitante h-full">
          <Hero />
        </div>
      </>
    );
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
  if (hasSession) return <>{leerTab}<CascaraApp><h1 className="sr-only">Chat normativo</h1>{contenido}</CascaraApp></>;

  return (
    <div className="flex h-full flex-col bg-concrete-900">
      {leerTab}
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
