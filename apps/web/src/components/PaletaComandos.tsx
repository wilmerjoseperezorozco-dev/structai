"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Boxes, Search } from "lucide-react";
import clsx from "clsx";
import catalogo from "@/data/motores.json";
import { NAV_LATERAL, pantallaDe, type ItemNav } from "@/lib/navegacion";

// Paleta Ctrl+K (#210, F2): salta a una pantalla o a un motor escribiendo parte de su nombre, de lo que calcula o
// de su norma. Los motores salen de motores.json, así que uno nuevo aparece aquí sin tocar este archivo.

interface Opcion {
  id: string;
  tipo: "Pantalla" | "Motor";
  label: string;
  descripcion: string;
  href: string;
  texto: string; // en minúsculas y sin tildes, para buscar
  icon: ItemNav["icon"];
}

export function normalizar(s: string): string {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLocaleLowerCase("es");
}

const PANTALLAS: Opcion[] = NAV_LATERAL.map((i) => ({
  id: `p:${i.href}`,
  tipo: "Pantalla",
  label: i.label,
  descripcion: i.descripcion,
  href: i.href,
  texto: normalizar(`${i.label} ${i.descripcion}`),
  icon: i.icon,
}));

const MOTORES: Opcion[] = catalogo.motores.map((m) => ({
  id: `m:${m.paquete}`,
  tipo: "Motor",
  label: m.nombre,
  descripcion: m.que_calcula,
  // Con pantalla propia, va a ella; si no, a su ficha en el catálogo.
  href: pantallaDe(m.paquete) ?? `/catalogo?q=${encodeURIComponent(m.nombre)}`,
  texto: normalizar(`${m.nombre} ${m.que_calcula} ${m.normas.join(" ")} ${m.paquete}`),
  icon: Boxes,
}));

const MAX_RESULTADOS = 9;

export function buscarOpciones(consulta: string): Opcion[] {
  const palabras = normalizar(consulta).split(/\s+/).filter(Boolean);
  if (palabras.length === 0) return PANTALLAS;
  const coincide = (o: Opcion) => palabras.every((p) => o.texto.includes(p));
  // Primero las que empiezan por la consulta en el nombre, luego el resto, pantallas antes que motores.
  const inicio = normalizar(consulta.trim());
  const puntaje = (o: Opcion) => (normalizar(o.label).startsWith(inicio) ? 0 : 1) + (o.tipo === "Pantalla" ? 0 : 0.5);
  return [...PANTALLAS, ...MOTORES].filter(coincide).sort((a, b) => puntaje(a) - puntaje(b)).slice(0, MAX_RESULTADOS);
}

export default function PaletaComandos({ abierta, cerrar }: { abierta: boolean; cerrar: () => void }) {
  const router = useRouter();
  const [consulta, setConsulta] = useState("");
  const [indice, setIndice] = useState(0);
  const entrada = useRef<HTMLInputElement>(null);
  const foco = useRef<Element | null>(null);
  const idLista = useId();

  const opciones = useMemo(() => buscarOpciones(consulta), [consulta]);

  useEffect(() => {
    if (!abierta) return;
    foco.current = document.activeElement;
    setConsulta("");
    setIndice(0);
    entrada.current?.focus();
    return () => {
      // Al cerrar, el foco vuelve a donde estaba (el botón de buscar o la página).
      if (foco.current instanceof HTMLElement) foco.current.focus();
    };
  }, [abierta]);

  useEffect(() => setIndice(0), [consulta]);

  if (!abierta) return null;

  const ir = (o: Opcion | undefined) => {
    if (!o) return;
    cerrar();
    router.push(o.href);
  };

  const teclas = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setIndice((i) => Math.min(i + 1, opciones.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setIndice((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      ir(opciones[indice]);
    } else if (e.key === "Escape") {
      e.preventDefault();
      cerrar();
    } else if (e.key === "Tab") {
      e.preventDefault(); // el foco se queda en la caja mientras la paleta está abierta
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-ink-950/40 px-4 pt-[12vh]" onMouseDown={cerrar}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Ir a una pantalla o un motor"
        onMouseDown={(e) => e.stopPropagation()}
        className="w-full max-w-xl overflow-hidden rounded-2xl border border-concrete-700 bg-concrete-900 shadow-xl"
      >
        <div className="flex items-center gap-2 border-b border-concrete-800 px-4">
          <Search size={16} className="shrink-0 text-concrete-500" aria-hidden />
          <input
            ref={entrada}
            role="combobox"
            aria-expanded="true"
            aria-controls={idLista}
            aria-activedescendant={opciones[indice] ? `${idLista}-${indice}` : undefined}
            aria-label="Buscar pantalla o motor"
            value={consulta}
            onChange={(e) => setConsulta(e.target.value)}
            onKeyDown={teclas}
            placeholder="Busca una pantalla, un motor o una norma"
            className="w-full bg-transparent py-3.5 text-sm text-concrete-50 outline-none placeholder:text-concrete-500"
          />
          <kbd className="shrink-0 rounded border border-concrete-700 px-1.5 py-0.5 text-[10px] text-concrete-500">Esc</kbd>
        </div>

        {opciones.length === 0 ? (
          <p className="px-4 py-6 text-sm text-concrete-400">
            Nada coincide con «{consulta}». Prueba con el nombre de una norma, como NSR-10 o RAS.
          </p>
        ) : (
          <ul id={idLista} role="listbox" aria-label="Resultados" className="max-h-[60vh] overflow-y-auto py-1.5">
            {opciones.map((o, k) => {
              const Icono = o.icon;
              return (
                <li
                  key={o.id}
                  id={`${idLista}-${k}`}
                  role="option"
                  aria-selected={k === indice}
                  onMouseMove={() => setIndice(k)}
                  onClick={() => ir(o)}
                  className={clsx(
                    "mx-1.5 flex cursor-pointer items-start gap-3 rounded-lg px-3 py-2",
                    k === indice ? "bg-concrete-800" : ""
                  )}
                >
                  <Icono size={16} className="mt-0.5 shrink-0 text-concrete-400" aria-hidden />
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm text-concrete-50">{o.label}</span>
                    <span className="block truncate text-xs text-concrete-400">{o.descripcion}</span>
                  </span>
                  <span className="shrink-0 text-[10px] text-concrete-500">{o.tipo}</span>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
