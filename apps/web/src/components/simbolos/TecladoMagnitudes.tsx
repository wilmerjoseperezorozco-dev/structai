"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { etiqueta, filtrar, type Magnitud } from "@/lib/magnitudes";

/**
 * Lista de magnitudes con su símbolo (#1531, S5). Un solo punto de tabulación: las flechas recorren la lista.
 * Dos magnitudes pueden compartir símbolo (ρ es cuantía y también densidad): por eso siempre se ve el nombre.
 */
export function TecladoMagnitudes({ alElegir, alCerrar }: { alElegir: (m: Magnitud) => void; alCerrar: () => void }) {
  const [busqueda, setBusqueda] = useState("");
  const [activo, setActivo] = useState(0);
  const buscar = useRef<HTMLInputElement>(null);
  const botones = useRef<(HTMLButtonElement | null)[]>([]);
  const id = useId();
  const lista = filtrar(busqueda);
  useEffect(() => { buscar.current?.focus(); }, []);

  const ir = (i: number) => { setActivo(i); botones.current[i]?.focus(); };
  const teclas = (e: KeyboardEvent) => {
    if (e.key === "Escape") { e.preventDefault(); alCerrar(); return; }
    const enBusqueda = e.target === buscar.current;
    if (!lista.length || (enBusqueda && e.key !== "ArrowDown")) return;
    const destino = { ArrowDown: enBusqueda ? 0 : Math.min(activo + 1, lista.length - 1), ArrowUp: activo - 1, Home: 0, End: lista.length - 1 }[e.key];
    if (destino === undefined) return;
    e.preventDefault();
    if (destino < 0) buscar.current?.focus(); else ir(destino);
  };

  return (
    <div role="dialog" aria-labelledby={`${id}-t`} onKeyDown={teclas} className="absolute inset-x-4 bottom-full z-20 flex max-h-[min(60vh,26rem)] flex-col rounded-2xl border border-concrete-500 bg-concrete-800 p-3 shadow-lg">
      <div className="flex items-center justify-between gap-2">
        <h2 id={`${id}-t`} className="text-sm font-semibold text-concrete-100">Insertar una magnitud</h2>
        <button type="button" onClick={alCerrar} className="min-h-[44px] rounded-lg px-3 text-sm text-concrete-200 underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-500">Cerrar</button>
      </div>
      <label htmlFor={`${id}-b`} className="block text-xs text-concrete-300">Busca por nombre o símbolo</label>
      <input ref={buscar} id={`${id}-b`} type="search" value={busqueda} autoComplete="off" aria-describedby={`${id}-n`} aria-controls={`${id}-l`}
        onChange={(e) => { setBusqueda(e.target.value); setActivo(0); }}
        className="mt-1 min-h-[44px] w-full rounded-lg border border-concrete-500 bg-transparent px-3 text-sm text-concrete-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-500" />
      <p id={`${id}-n`} role="status" className="my-1 text-xs text-concrete-300">
        {lista.length === 0 ? "Ninguna magnitud coincide. Escríbela con palabras en tu pregunta." : `${lista.length} ${lista.length === 1 ? "magnitud" : "magnitudes"}. Muévete con las flechas.`}
      </p>
      <ul id={`${id}-l`} aria-label="Magnitudes" className="min-h-0 flex-1 overflow-y-auto">
        {lista.map((m, i) => (
          <li key={m.clave}>
            <button ref={(b) => { botones.current[i] = b; }} type="button" tabIndex={i === activo ? 0 : -1} aria-label={etiqueta(m)}
              onFocus={() => setActivo(i)} onClick={() => alElegir(m)}
              className="flex min-h-[44px] w-full items-center gap-3 rounded-lg px-2 text-left text-sm text-concrete-100 hover:bg-concrete-900 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-500">
              <span className="w-14 flex-shrink-0 text-center text-lg">{m.simbolo}</span>
              <span className="flex-1">{m.nombre}</span>
              {m.unidad !== "-" && <span className="text-xs text-concrete-300">{m.unidad}</span>}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
