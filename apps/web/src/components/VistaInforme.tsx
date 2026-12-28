"use client";

import { useRef } from "react";
import { Check, Printer, TriangleAlert, X } from "lucide-react";
import clsx from "clsx";
import { ESTADO, informeHtml, type Informe } from "@/lib/informe";
import { imprimir } from "@/lib/memoria-html";

const TONO = {
  cumple: "border-green-300 bg-green-50 text-green-800",
  no_cumple: "border-red-300 bg-red-50 text-red-800",
  sin_verificar: "border-amber-300 bg-amber-50 text-amber-800",
} as const;
const ICONO = { cumple: Check, no_cumple: X, sin_verificar: TriangleAlert } as const;

function Tabla({ titulo, cabeza, children }: { titulo: string; cabeza: string[]; children: React.ReactNode }) {
  return (
    <section>
      <h3 className="mb-1 text-sm font-semibold text-concrete-50">{titulo}</h3>
      {/* En el celular la tabla se desplaza dentro de su caja, no la página. */}
      <div className="overflow-x-auto" tabIndex={0} role="group" aria-label={titulo}>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-concrete-600 text-concrete-400">
              {cabeza.map((c) => <th key={c} scope="col" className="py-1.5 pr-3 font-medium">{c}</th>)}
            </tr>
          </thead>
          <tbody className="tabular-nums text-concrete-100">{children}</tbody>
        </table>
      </div>
    </section>
  );
}

/** Resultado de un motor: primero qué construir y si cumple, luego el dibujo, y al final el detalle y los supuestos. */
export default function VistaInforme({ informe: i, titulo, proyecto, datos }: {
  informe: Informe;
  titulo: string;
  proyecto: string;
  datos: { etiqueta: string; valor: string }[];
}) {
  const dibujo = useRef<HTMLDivElement>(null);
  const Icono = i.estado && ICONO[i.estado];
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-display text-2xl font-semibold leading-tight text-navy-900">{i.titular}</p>
          {i.estado && Icono && (
            <p className={clsx("mt-2 inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-sm font-medium", TONO[i.estado])}>
              <Icono size={15} aria-hidden /> {ESTADO[i.estado]}
            </p>
          )}
          {i.falta && <p className="mt-1.5 text-sm text-concrete-300">{i.falta}</p>}
        </div>
        <button
          type="button"
          onClick={() => imprimir(informeHtml(titulo, proyecto, datos, i, dibujo.current?.querySelector("svg")?.outerHTML ?? ""))}
          className="flex min-h-10 items-center gap-1.5 rounded-lg border border-concrete-700 bg-concrete-800 px-3 text-sm text-concrete-200 transition hover:border-concrete-500"
        >
          <Printer size={15} aria-hidden /> Imprimir memoria
        </button>
      </div>

      {i.dibujo && <div ref={dibujo} className="rounded-xl border border-concrete-700 bg-concrete-800 p-3">{i.dibujo}</div>}

      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
        {i.cifras.map((c) => (
          <div key={c.nombre}>
            <dt className="text-xs text-concrete-400">{c.nombre}</dt>
            <dd className="text-sm font-semibold tabular-nums text-concrete-50">{c.valor}</dd>
          </div>
        ))}
      </dl>

      {i.advertencias.length > 0 && (
        <div role="note" className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-amber-800">
          <p className="text-sm font-semibold">Ten en cuenta</p>
          <ul className="mt-1 list-disc space-y-1 pl-4 text-xs">{i.advertencias.map((a) => <li key={a}>{a}</li>)}</ul>
        </div>
      )}

      {i.verificaciones.length > 0 && (
        <Tabla titulo="Verificaciones" cabeza={["Verificación", "Valor", "Límite", "Norma", ""]}>
          {i.verificaciones.map((v) => (
            <tr key={v.nombre + v.norma} className="border-b border-concrete-700 align-top">
              <td className="min-w-40 py-1.5 pr-3">{v.nombre}</td>
              <td className="whitespace-nowrap py-1.5 pr-3">{v.valor}</td>
              <td className="whitespace-nowrap py-1.5 pr-3">{v.limite}</td>
              <td className="py-1.5 pr-3 text-concrete-400">{v.norma}</td>
              <td className={clsx("whitespace-nowrap py-1.5 font-medium", v.cumple ? "text-green-800" : "text-red-800")}>{v.cumple ? "Cumple" : "No cumple"}</td>
            </tr>
          ))}
        </Tabla>
      )}

      {i.tablas.map((t) => (
        <Tabla key={t.titulo} titulo={t.titulo} cabeza={t.cabeza}>
          {t.filas.map((f, k) => (
            <tr key={k} className="border-b border-concrete-700 align-top">{f.map((c, n) => <td key={n} className="py-1.5 pr-3">{c}</td>)}</tr>
          ))}
        </Tabla>
      ))}

      <details className="text-xs text-concrete-300">
        <summary className="cursor-pointer py-1 text-sm font-medium text-navy-600">Supuestos y lo que no se verifica</summary>
        <ul className="mt-1 list-disc space-y-1 pl-4">{i.supuestos.map((s) => <li key={s}>{s}</li>)}</ul>
        <p className="mt-2">Referencia: {i.norma}</p>
      </details>
      <p className="text-xs text-concrete-400">{i.aviso}</p>
    </div>
  );
}
