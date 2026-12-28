"use client";

import { useState } from "react";
import { Trash2 } from "lucide-react";
import ResultView from "@/components/aquai/ResultView";
import VistaInforme from "@/components/VistaInforme";
import type { Informe } from "@/lib/informe";
import { formatearFechaColombia } from "@/lib/fecha";
import { borrarGuardado, type Guardado } from "@/lib/guardados";

/** Un resultado guardado con una versión anterior del motor puede no tener lo que pide el dibujo: entonces se listan los campos. */
function informeDe(c: Guardado): Informe | null {
  try {
    return c.informe?.(c.resultados, c.entradas) ?? null;
  } catch {
    return null;
  }
}

/** Un cálculo guardado desde un panel: se abre para ver datos y resultado, y se puede borrar con confirmación. */
export default function CalculoGuardado({ c, onBorrado }: { c: Guardado; onBorrado: () => void }) {
  const [abierto, setAbierto] = useState(false);
  const [confirmar, setConfirmar] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const informe = abierto ? informeDe(c) : null;
  const borrar = async () => {
    setError(null);
    const e = await borrarGuardado(c);
    if (e) setError(e);
    else onBorrado();
  };
  return (
    <details className="rounded-xl border border-concrete-700 bg-concrete-800" onToggle={(e) => setAbierto(e.currentTarget.open)}>
      <summary className="flex min-h-11 cursor-pointer items-center justify-between gap-3 px-3 py-2">
        <span className="min-w-0">
          <span className="block text-sm text-concrete-100">{c.modulo}</span>
          <span className="block text-xs text-concrete-400">{c.area}</span>
        </span>
        <span className="shrink-0 text-xs text-concrete-400">{formatearFechaColombia(c.creado, { dateStyle: "medium" })}</span>
      </summary>
      {abierto && (
        <div className="space-y-4 border-t border-concrete-700 p-3">
          {informe ? (
            <VistaInforme informe={informe} titulo={c.modulo} proyecto={c.nombre} datos={c.datos} />
          ) : (
            <>
              <div>
                <h3 className="mb-1 text-sm font-semibold text-concrete-50">Datos con que se calculó</h3>
                <ResultView data={c.entradas} />
              </div>
              <div>
                <h3 className="mb-1 text-sm font-semibold text-concrete-50">Resultado</h3>
                <ResultView data={c.resultados} />
              </div>
            </>
          )}
          {confirmar ? (
            <div className="flex flex-wrap items-center gap-2 text-sm text-concrete-200">
              <span>¿Borrar este cálculo? No se puede recuperar.</span>
              <button type="button" onClick={borrar} className="min-h-10 rounded-lg border border-red-300 px-3 text-red-800 hover:bg-red-50">Sí, borrar</button>
              <button type="button" onClick={() => setConfirmar(false)} className="min-h-10 rounded-lg border border-concrete-700 px-3 hover:border-concrete-500">Conservar</button>
            </div>
          ) : (
            <button type="button" onClick={() => setConfirmar(true)} className="flex min-h-10 items-center gap-1.5 text-sm text-concrete-400 hover:text-red-800">
              <Trash2 size={14} aria-hidden /> Borrar
            </button>
          )}
          {error && <p role="alert" className="text-xs text-red-800">{error}</p>}
        </div>
      )}
    </details>
  );
}
