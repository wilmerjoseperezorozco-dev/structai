"use client";

import dynamic from "next/dynamic";

const APUPanel = dynamic(() => import("@/components/APUPanel"), { ssr: false });
const ApuLotePanel = dynamic(() => import("@/components/ApuLotePanel"), { ssr: false });

export default function APUPage() {
  return (
    <div className="max-w-4xl py-6 lg:px-4">
      <header className="px-4">
        <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">Análisis de precios unitarios</h1>
        <p className="mt-1 text-sm text-concrete-400">Escribe la cantidad y elige una actividad del catálogo para ver su desglose.</p>
      </header>
      <APUPanel />
      <div className="mt-4 px-4">
        <ApuLotePanel />
      </div>
    </div>
  );
}
