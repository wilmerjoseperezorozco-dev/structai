"use client";

import { useEffect, useState } from "react";
import { Building, NotebookPen, Calculator, Boxes, FolderOpen, TrendingUp, ChevronRight, MessageSquare, Scan } from "lucide-react";
import Link from "next/link";
import { CalculadoraViga } from "@/components/CalculadoraViga";
import { VEREDICTO } from "@/components/portada/Secciones";
import catalogo from "@/data/motores.json";
import hipotesis from "@/data/hipotesis.json";
import { COBROS_ACTIVOS, PLANES, formatCOP, planVigente } from "@/lib/freemium";
import { supabase, type UserPlan } from "@/lib/supabase";

// Saludo según la hora de Colombia, no un «Buenos días» fijo.
function saludo(): string {
  const h = Number(new Intl.DateTimeFormat("es-CO", { hour: "numeric", hourCycle: "h23", timeZone: "America/Bogota" }).format(new Date()));
  return h < 12 ? "Buenos días" : h < 19 ? "Buenas tardes" : "Buenas noches";
}

// Cupos reales del plan: los mismos que aplica la API (LIMITE_* en apps/api/main.py, espejados en lib/freemium.ts).
function textoPlan(plan: UserPlan): string {
  if (plan === "free") {
    return `Plan Gratis: ${PLANES.free.apu_por_mes} cálculos de APU y ${PLANES.free.consultas_por_mes} consultas al mes`;
  }
  if (plan === "pro") return `Plan Pro: APU sin cupo mensual y ${PLANES.pro.consultas_por_mes} consultas al mes`;
  return `Plan ${PLANES[plan].nombre}: sin cupo mensual de APU ni de consultas`;
}

// Cifras generadas (scripts/inventario/, comprobadas en CI): no se escriben a mano para que Inicio no se atrase.
const PRUEBAS = catalogo.motores.reduce((s, m) => s + m.pruebas, 0);

const ACCESOS_RAPIDOS = [
  {
    href: "/edificio",
    icon: <Building size={22} className="text-navy-700" />,
    titulo: "Diseñar un edificio",
    sub: "Pórtico en 3D, con refuerzo y memoria para imprimir",
    bg: "bg-navy-50 border-navy-200",
  },
  {
    href: "/bitacora",
    icon: <NotebookPen size={22} className="text-navy-700" />,
    titulo: "Dictar la bitácora de obra",
    sub: "Habla y queda escrito, por tipo y por fecha",
    bg: "bg-navy-50 border-navy-200",
  },
  {
    href: "/?tab=chat",
    icon: <MessageSquare size={22} className="text-cyan-800" />,
    titulo: "Consulta normativa",
    sub: "Chat RAG · NTC/NSR-10",
    bg: "bg-cyan-50 border-cyan-300",
  },
  {
    href: "/apu",
    icon: <Calculator size={22} className="text-brand-400" />,
    titulo: "Calcular APU",
    sub: "Catálogo de precios StructAI 2026 · Monte Carlo",
    bg: "bg-brand-900/30 border-brand-700/40",
  },
  {
    href: "/?tab=detect",
    icon: <Scan size={22} className="text-purple-800" />,
    titulo: "Detección foto",
    sub: "Elementos estructurales en una foto",
    bg: "bg-purple-50 border-purple-300",
  },
  {
    href: "/catalogo",
    icon: <Boxes size={22} className="text-orange-800" />,
    titulo: "Motores",
    sub: `${catalogo.motores.length} motores · ${PRUEBAS.toLocaleString("es-CO")} pruebas automáticas`,
    bg: "bg-orange-50 border-orange-300",
  },
  {
    href: "/proyectos",
    icon: <FolderOpen size={22} className="text-green-800" />,
    titulo: "Mis proyectos",
    sub: "APUs guardados y trazabilidad",
    bg: "bg-green-50 border-green-300",
  },
];

// Reactivado 2026-08-01 (historia; desde la auditoría de 2026-12-14 el CTA solo se muestra al plan Gratis y solo
// menciona lo que Pro de verdad cambia: cupos y proyectos. No hay exportación PDF en la app con sesión todavía).
// Reactivado 2026-08-01: estaba oculto porque decía "APU ilimitados" justo
// debajo del saludo que dice "sin límite de cálculos durante esta prueba"
// (se contradecían) y porque Wompi no estaba conectado ("Ver planes" no
// llevaba a nada real). Ya arreglado: el texto ahora resalta beneficios que
// NO están cubiertos por el acceso abierto del piloto (PDF trazable,
// proyectos ilimitados, seguridad industrial), y "Ver planes" → /pricing
// tiene el botón "Activar Pro" conectado al checkout de Wompi.
const MOSTRAR_UPGRADE_CTA = true;

export default function DashboardPage() {
  const [plan, setPlan] = useState<UserPlan | null>(null);
  const [nombre, setNombre] = useState<string | null>(null);
  const [hola, setHola] = useState("Hola");

  useEffect(() => {
    setHola(saludo());
    let cancelado = false;
    (async () => {
      try {
        const { data } = await supabase.auth.getSession();
        const uid = data.session?.user.id;
        if (!uid) return;
        const { data: perfil } = await supabase.from("profiles").select("*").eq("id", uid).maybeSingle();
        if (cancelado || !perfil) return;
        setPlan(planVigente(perfil));
        setNombre(perfil.nombre ?? null);
      } catch {
        // Sin perfil no se muestra el plan; el resto de Inicio funciona igual.
      }
    })();
    return () => {
      cancelado = true;
    };
  }, []);

  return (
    <div className="flex flex-col gap-6 px-4 py-6 lg:px-8">

      {/* Saludo */}
      <div>
        <p className="text-xs text-concrete-500 mb-1">{hola}</p>
        <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">{nombre || "Ingeniero"}</h1>
        {plan && <p className="text-xs text-concrete-400 mt-0.5">{textoPlan(plan)}</p>}
      </div>

      {/* Un cálculo real al entrar: el motor de vigas compilado a WebAssembly, sin gastar cupo ni llamar a la API. */}
      <CalculadoraViga compacta />

      {/* Accesos rápidos */}
      <div className="space-y-3">
        <p className="text-xs font-semibold text-concrete-400 uppercase tracking-widest">Accesos rápidos</p>
        {ACCESOS_RAPIDOS.map((a) => (
          <Link
            key={a.href}
            href={a.href}
            className={`flex items-center gap-4 border rounded-2xl px-4 py-4 transition hover:opacity-90 ${a.bg}`}
          >
            <div className="flex-shrink-0">{a.icon}</div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-concrete-50">{a.titulo}</p>
              <p className="text-xs text-concrete-400 mt-0.5">{a.sub}</p>
            </div>
            <ChevronRight size={16} className="text-concrete-500 flex-shrink-0" />
          </Link>
        ))}
      </div>

      {/* Lo último que se comprobó, con su veredicto aunque salga en contra. */}
      <section aria-labelledby="titulo-comprobado" className="space-y-2">
        <div>
          <h2 id="titulo-comprobado" className="text-sm font-semibold text-concrete-100">Lo último que comprobamos</h2>
          <p className="text-xs text-concrete-500">
            {hipotesis.confirmadas} de {hipotesis.total} hipótesis confirmadas. Las que salen en contra también se publican.
          </p>
        </div>
        <ul className="divide-y divide-concrete-700 rounded-2xl border border-concrete-700">
          {hipotesis.ultimas.slice(0, 3).map((h) => (
            <li key={h.id} className="px-4 py-3">
              <p className={h.adversa ? "text-xs font-semibold text-[#B4530C]" : "text-xs font-semibold text-navy-700"}>
                {VEREDICTO[h.veredicto] ?? h.veredicto}
              </p>
              <p className="mt-0.5 text-xs leading-relaxed text-concrete-300">
                {h.titulo}
                {h.issue && (
                  <>
                    {" "}
                    <a href={h.issue} target="_blank" rel="noopener noreferrer"
                      className="whitespace-nowrap text-concrete-500 underline underline-offset-4 hover:text-navy-700">
                      ver registro
                    </a>
                  </>
                )}
              </p>
            </li>
          ))}
        </ul>
      </section>

      {/* Upgrade CTA — oculto durante el piloto de acceso abierto, ver nota arriba */}
      {COBROS_ACTIVOS && MOSTRAR_UPGRADE_CTA && plan === "free" && (
        <div className="bg-brand-950 border border-brand-700/50 rounded-2xl p-4">
          <div className="flex items-start gap-3">
            <TrendingUp size={20} className="text-brand-400 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              <p className="text-sm font-semibold text-concrete-50">Activa Pro por {formatCOP(PLANES.pro.precio_mes)}/mes</p>
              <p className="text-xs text-concrete-400 mt-0.5">
                APU y proyectos sin cupo, y {PLANES.pro.consultas_por_mes} consultas al chat por mes
              </p>
            </div>
          </div>
          <Link
            href="/pricing"
            className="block mt-3 w-full text-center bg-brand-600 hover:bg-brand-500 text-ink-950 text-sm font-semibold py-2.5 rounded-xl transition"
          >
            Ver planes
          </Link>
        </div>
      )}
    </div>
  );
}
