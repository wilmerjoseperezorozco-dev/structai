"use client";

import { useEffect, useState } from "react";
import { BadgeCheck, Github, Star } from "lucide-react";
import clsx from "clsx";

// Marca de StructAI (2026-12-11, issue #210): escudo, cercha triangular y mapa de Latinoamérica con curvas de nivel.
// El SVG vive en public/logo/ (versión clara y oscura); "Struct" va en azul marino y "AI" en el naranja del logo.

export const REPO_URL = "https://github.com/wilmerjoseperezorozco-dev/structai";
export const REPO_API = "https://api.github.com/repos/wilmerjoseperezorozco-dev/structai";
export const DOI = "10.5281/zenodo.21851529";
export const DOI_URL = `https://doi.org/${DOI}`;

export function LogoSimbolo({ size = 32, oscuro = false, className }: { size?: number; oscuro?: boolean; className?: string }) {
  return (
    // eslint-disable-next-line @next/next/no-img-element -- SVG estático y pequeño: next/image no aporta nada aquí.
    <img
      src={oscuro ? "/logo/structai-simbolo-oscuro.svg" : "/logo/structai-simbolo.svg"}
      width={size}
      height={Math.round(size * 1.033)}
      alt=""
      aria-hidden="true"
      className={clsx("flex-shrink-0", className)}
    />
  );
}

export function Marca({ size = 30, className }: { size?: number; className?: string }) {
  return (
    <span className={clsx("inline-flex items-center gap-2", className)} aria-label="StructAI">
      <LogoSimbolo size={size} />
      <span className="text-[1.05rem] font-bold leading-none tracking-tight" aria-hidden="true">
        <span className="text-navy-700">Struct</span>
        <span className="text-[#C25A12]">AI</span>
      </span>
    </span>
  );
}

// Formato compacto de estrellas, como lo muestran los sitios de código abierto: 1.234 → "1,2 k".
function estrellasCortas(n: number): string {
  return n >= 1000 ? `${(n / 1000).toLocaleString("es-CO", { maximumFractionDigits: 1 })} k` : String(n);
}

// Botones de confianza del encabezado: código abierto en GitHub y registro científico en Zenodo.
// El conteo de estrellas solo aparece desde 50: un número bajo resta en vez de sumar. Si la API de GitHub falla o
// limita la consulta, el botón queda igual sin conteo.
export function EnlacesProyecto({ compacto = false }: { compacto?: boolean }) {
  const [estrellas, setEstrellas] = useState<number | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    fetch(REPO_API, { signal: ctrl.signal })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && typeof d.stargazers_count === "number") setEstrellas(d.stargazers_count);
      })
      .catch(() => {});
    return () => ctrl.abort();
  }, []);

  const boton =
    "inline-flex items-center gap-1.5 rounded-lg border border-concrete-700 bg-concrete-800 px-2.5 py-1.5 text-xs font-medium text-concrete-200 transition hover:border-navy-300 hover:text-navy-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500";

  return (
    <div className="flex items-center gap-2">
      <a href={REPO_URL} target="_blank" rel="noopener noreferrer" className={boton} title="Código abierto en GitHub">
        <Github size={14} aria-hidden="true" />
        <span className={clsx(compacto ? "sr-only" : "sr-only sm:not-sr-only")}>GitHub</span>
        {estrellas !== null && estrellas >= 50 && (
          <span className="inline-flex items-center gap-0.5 border-l border-concrete-700 pl-1.5 text-concrete-400">
            <Star size={12} aria-hidden="true" />
            {estrellasCortas(estrellas)}
          </span>
        )}
      </a>
      <a href={DOI_URL} target="_blank" rel="noopener noreferrer" className={boton} title={`Registro científico en Zenodo, DOI ${DOI}`}>
        <BadgeCheck size={14} aria-hidden="true" className="text-[#C25A12]" />
        <span className={clsx(compacto ? "sr-only" : "sr-only sm:not-sr-only")}>Zenodo</span>
        <span className={clsx("font-mono text-[11px] text-concrete-400", compacto ? "sr-only" : "hidden sm:inline")}>DOI</span>
      </a>
    </div>
  );
}
