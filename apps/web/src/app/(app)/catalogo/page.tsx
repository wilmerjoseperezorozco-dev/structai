"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { BookOpen, ChevronRight, Plug, Search } from "lucide-react";
import catalogo from "@/data/motores.json";
import hipotesis from "@/data/hipotesis.json";
import { pantallaDe } from "@/lib/navegacion";

// Catálogo de motores con sesión (#210). Todo sale de motores.json e hipotesis.json, que generan los scripts de
// scripts/inventario/ y que el CI comprueba contra el repo: un motor nuevo aparece aquí sin editar esta página.

const REPO = "https://github.com/wilmerjoseperezorozco-dev/structai";

type Motor = (typeof catalogo.motores)[number];
const MOTORES = catalogo.motores as Motor[];
const PRUEBAS = MOTORES.reduce((s, m) => s + m.pruebas, 0);
const fmtEntero = (n: number) => n.toLocaleString("es-CO");

type Grupo = { clave: string; titulo: string; explicacion: string; motores: Motor[] };

function agrupar(lista: Motor[]): Grupo[] {
  const enApp = lista.filter((m) => pantallaDe(m.paquete));
  const porApi = lista.filter((m) => !pantallaDe(m.paquete) && m.estado === "con endpoint");
  const enPreparacion = lista.filter((m) => !pantallaDe(m.paquete) && m.estado !== "con endpoint");
  return [
    { clave: "app", titulo: "Con pantalla en la app", explicacion: "Se usan desde aquí, con formulario.", motores: enApp },
    {
      clave: "api",
      titulo: "Disponibles por API",
      explicacion: "Calculan desde la API o la integración con tu asistente; la pantalla llega después.",
      motores: porApi,
    },
    {
      clave: "prep",
      titulo: "En preparación",
      explicacion: "El motor y sus pruebas existen, pero todavía no responde en producción.",
      motores: enPreparacion,
    },
  ].filter((g) => g.motores.length > 0);
}

function coincide(m: Motor, q: string): boolean {
  if (!q) return true;
  const texto = `${m.nombre} ${m.que_calcula} ${m.normas.join(" ")} ${m.paquete}`.toLocaleLowerCase("es");
  return q
    .toLocaleLowerCase("es")
    .split(/\s+/)
    .filter(Boolean)
    .every((palabra) => texto.includes(palabra));
}

function FichaMotor({ m }: { m: Motor }) {
  const pantalla = pantallaDe(m.paquete);
  return (
    <li className="rounded-2xl border border-concrete-700 bg-concrete-800 p-4">
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-sm font-semibold text-concrete-50">{m.nombre}</h3>
        <span className="shrink-0 font-mono text-[11px] tabular-nums text-concrete-500">
          {fmtEntero(m.pruebas)} pruebas
        </span>
      </div>
      <p className="mt-1 text-xs leading-relaxed text-concrete-300">{m.que_calcula}</p>
      {m.normas.length > 0 && <p className="mt-2 text-[11px] leading-snug text-[#93430A]">{m.normas.join(" · ")}</p>}

      {m.limites.length > 0 && (
        <details className="mt-2 text-xs text-concrete-400">
          <summary className="cursor-pointer select-none text-concrete-300 hover:text-concrete-100">
            {m.limites.length === 1 ? "1 límite declarado" : `${m.limites.length} límites declarados`}
          </summary>
          <ul className="mt-1.5 list-disc space-y-1 pl-4 leading-relaxed">
            {m.limites.map((l) => (
              <li key={l}>{l}</li>
            ))}
          </ul>
        </details>
      )}

      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        {pantalla && (
          <Link
            href={pantalla}
            className="inline-flex items-center gap-1 rounded-lg bg-brand-600 px-3 py-1.5 font-semibold text-ink-950 transition hover:bg-brand-500"
          >
            Abrir <ChevronRight size={13} aria-hidden="true" />
          </Link>
        )}
        <a
          href={`${REPO}/tree/master/packages/${m.paquete}`}
          target="_blank"
          rel="noopener noreferrer"
          className="rounded-lg border border-concrete-600 px-3 py-1.5 text-concrete-200 transition hover:border-navy-400"
        >
          Código y pruebas
        </a>
      </div>
    </li>
  );
}

function ContenidoCatalogo() {
  const [q, setQ] = useState("");
  // La paleta Ctrl+K abre /catalogo?q=<motor> para un motor sin pantalla propia (también estando ya aquí).
  const params = useSearchParams();
  useEffect(() => {
    const desdeUrl = params.get("q");
    if (desdeUrl !== null) setQ(desdeUrl);
  }, [params]);
  const grupos = useMemo(() => agrupar(MOTORES.filter((m) => coincide(m, q.trim()))), [q]);
  const visibles = grupos.reduce((s, g) => s + g.motores.length, 0);

  return (
    <div className="flex flex-col gap-6 px-4 py-6 lg:px-8">
      <div>
        <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">Catálogo de motores</h1>
        <p className="mt-1 text-sm text-concrete-300">Qué calcula cada motor, qué normas usa y dónde no sirve.</p>
        <p className="mt-1 text-xs leading-relaxed text-concrete-400">
          {MOTORES.length} motores de cálculo con {fmtEntero(PRUEBAS)} pruebas automáticas. {hipotesis.confirmadas} de{" "}
          {hipotesis.total} hipótesis registradas se confirmaron; {hipotesis.adversas} no se confirmaron o salieron en
          contra, y también están publicadas. Cada cifra se recalcula desde el repositorio en cada cambio.
        </p>
      </div>

      <label className="relative block">
        <span className="sr-only">Buscar un motor</span>
        <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-concrete-500" aria-hidden="true" />
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Buscar: viga, pilotes, B.6, licuación…"
          className="w-full rounded-xl border border-concrete-700 bg-concrete-950 py-2.5 pl-9 pr-3 text-sm text-concrete-50 placeholder:text-concrete-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500"
        />
      </label>

      {visibles === 0 ? (
        <p className="py-8 text-center text-sm text-concrete-400">
          Ningún motor coincide con «{q.trim()}». Prueba con el nombre del elemento o el numeral de la norma.
        </p>
      ) : (
        grupos.map((g) => (
          <section key={g.clave} aria-labelledby={`grupo-${g.clave}`} className="space-y-3">
            <div>
              <h2 id={`grupo-${g.clave}`} className="text-sm font-semibold text-concrete-100">
                {g.titulo} <span className="font-normal text-concrete-500">({g.motores.length})</span>
              </h2>
              <p className="text-xs text-concrete-500">{g.explicacion}</p>
            </div>
            <ul className="grid gap-3 md:grid-cols-2">
              {g.motores.map((m) => (
                <FichaMotor key={m.paquete} m={m} />
              ))}
            </ul>
          </section>
        ))
      )}

      <div className="grid gap-3 md:grid-cols-2">
        <Link
          href="/nsr10"
          className="flex items-center gap-3 rounded-2xl border border-concrete-700 px-4 py-3 transition hover:border-navy-400"
        >
          <BookOpen size={18} className="shrink-0 text-navy-500" aria-hidden="true" />
          <span className="flex-1 text-xs text-concrete-300">
            <span className="block text-sm font-semibold text-concrete-50">Consultar la NSR-10 por capítulo</span>
            Abre el chat con la pregunta lista para el título que elijas.
          </span>
        </Link>
        <Link
          href="/integraciones"
          className="flex items-center gap-3 rounded-2xl border border-concrete-700 px-4 py-3 transition hover:border-navy-400"
        >
          <Plug size={18} className="shrink-0 text-navy-500" aria-hidden="true" />
          <span className="flex-1 text-xs text-concrete-300">
            <span className="block text-sm font-semibold text-concrete-50">Usar los motores desde tu asistente</span>
            Conecta StructAI por MCP o llama la API con tu sesión.
          </span>
        </Link>
      </div>
    </div>
  );
}

// useSearchParams necesita un límite de Suspense para que la página se pueda prerenderizar.
export default function MotoresPage() {
  return (
    <Suspense fallback={null}>
      <ContenidoCatalogo />
    </Suspense>
  );
}
