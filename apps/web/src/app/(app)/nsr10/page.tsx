"use client";

import { useState } from "react";
import { Search, BookOpen, ChevronRight } from "lucide-react";
import { TITULOS_NSR10, type TituloNSR } from "@/lib/nsr10";
import Link from "next/link";
import clsx from "clsx";

const COLOR_MAP: Record<string, string> = {
  brand:  "bg-brand-900/40 border-brand-700/50 text-brand-300",
  orange: "bg-orange-50 border-orange-300 text-orange-800",
  slate:  "bg-slate-50 border-slate-300 text-slate-800",
  amber:  "bg-amber-50 border-amber-300 text-amber-800",
  green:  "bg-green-50 border-green-300 text-green-800",
  cyan:   "bg-cyan-50 border-cyan-300 text-cyan-800",
  yellow: "bg-yellow-50 border-yellow-300 text-yellow-800",
  brown:  "bg-orange-50 border-orange-300 text-orange-800",
  purple: "bg-purple-50 border-purple-300 text-purple-800",
  red:    "bg-red-50 border-red-300 text-red-800",
  teal:   "bg-teal-50 border-teal-300 text-teal-800",
};

const LETRA_TEXT: Record<string, string> = {
  brand: "text-ink-950",
};

const LETRA_BG: Record<string, string> = {
  brand:  "bg-brand-600",
  orange: "bg-orange-700",
  slate:  "bg-slate-700",
  amber:  "bg-amber-700",
  green:  "bg-green-700",
  cyan:   "bg-cyan-700",
  yellow: "bg-yellow-700",
  brown:  "bg-[#7A3A08]",
  purple: "bg-purple-700",
  red:    "bg-red-700",
  teal:   "bg-teal-700",
};

function TituloCard({ titulo, expanded, onToggle }: {
  titulo: TituloNSR;
  expanded: boolean;
  onToggle: () => void;
}) {
  const cc = COLOR_MAP[titulo.color] ?? COLOR_MAP.brand;
  const lb = LETRA_BG[titulo.color] ?? "bg-brand-600";
  const lt = LETRA_TEXT[titulo.color] ?? "text-white";

  return (
    <div className={clsx("border rounded-2xl overflow-hidden transition-colors", cc)}>
      <button
        onClick={onToggle}
        className="w-full flex items-center gap-3 p-4 text-left"
      >
        <div className={clsx("w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0", lb)}>
          <span className={clsx(lt, "font-bold text-lg leading-none")}>{titulo.letra}</span>
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-concrete-50 leading-snug">{titulo.nombre}</p>
          <p className="text-xs text-concrete-400 mt-0.5 line-clamp-1">{titulo.descripcion}</p>
        </div>
        <ChevronRight
          size={16}
          className={clsx("text-concrete-500 flex-shrink-0 transition-transform", expanded && "rotate-90")}
        />
      </button>

      {expanded && (
        <div className="border-t border-current/20 px-4 pb-3 pt-2 space-y-1.5">
          {titulo.capitulos.map((cap) => (
            // Cada capítulo abre el chat con una pregunta sobre él ya escrita (no la envía: el usuario la revisa).
            <Link
              key={cap.id}
              href={`/?tab=chat&pregunta=${encodeURIComponent(`¿Qué exige la NSR-10 en el capítulo ${cap.codigo} (${cap.nombre})? Cita los numerales.`)}`}
              className="w-full flex items-center justify-between text-left px-3 py-2 rounded-xl bg-concrete-900/60 hover:bg-concrete-800 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-400"
            >
              <div>
                <span className="text-xs font-mono text-concrete-400 mr-2">{cap.codigo}</span>
                <span className="text-sm text-concrete-200">{cap.nombre}</span>
              </div>
              <span className="text-xs text-concrete-500 flex-shrink-0 ml-2">Preguntar</span>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export default function NSR10Page() {
  const [query, setQuery] = useState("");
  const [expandido, setExpandido] = useState<string | null>(null);

  // Busca en nombres, descripciones y códigos de capítulo («C.21», «h.4»). Con un solo resultado se despliega solo.
  const q = query.trim().toLowerCase();
  const filtrados = q
    ? TITULOS_NSR10.filter((t) =>
        t.letra.toLowerCase() === q ||
        t.nombre.toLowerCase().includes(q) ||
        t.descripcion.toLowerCase().includes(q) ||
        t.capitulos.some((c) => c.nombre.toLowerCase().includes(q) || c.codigo.toLowerCase().startsWith(q))
      )
    : TITULOS_NSR10;

  return (
    <div className="flex flex-col h-full">
      {/* Buscador sticky */}
      <div className="sticky top-0 z-10 bg-concrete-900 px-4 pt-4 pb-3 border-b border-concrete-800">
        <div className="flex items-center gap-2 bg-concrete-800 border border-concrete-700 focus-within:border-brand-500 rounded-xl px-3 py-2.5">
          <Search size={15} className="text-concrete-500 flex-shrink-0" />
          <input
            type="search"
            aria-label="Buscar un título o capítulo de la NSR-10"
            placeholder="Buscar un título o capítulo, por ejemplo C.21…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 bg-transparent text-sm text-concrete-50 placeholder:text-concrete-500 outline-none"
          />
        </div>
        <div className="flex items-center gap-2 mt-2">
          <BookOpen size={11} className="text-concrete-500 flex-shrink-0" />
          <span className="text-xs text-concrete-500 tabular-nums">
            NSR-10, {TITULOS_NSR10.length} títulos. Toca un capítulo para preguntarle al asistente.
          </span>
        </div>
      </div>

      {/* Lista de títulos */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {filtrados.length === 0 && (
          <div className="text-center py-10 text-concrete-500 text-sm">
            No se encontraron resultados para &quot;{query}&quot;
          </div>
        )}
        {filtrados.map((titulo) => (
          <TituloCard
            key={titulo.id}
            titulo={titulo}
            expanded={expandido === titulo.id || (q !== "" && filtrados.length === 1)}
            onToggle={() => setExpandido(expandido === titulo.id ? null : titulo.id)}
          />
        ))}
      </div>
    </div>
  );
}
