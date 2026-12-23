"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import clsx from "clsx";
import { AMPLIFICACION, EDIFICIO, PISOS, RAMPA, RAMPA_DESDE, colorDe, elemento, utilizacion } from "./edificio";
import type { Direccion, Modo, Seleccion, Tipo } from "./edificio";
import type { Escena } from "./escena3d";

// Edificio de la portada (#210): lo diseñó el motor (ver edificio.ts) y aquí se puede girar, tocar y mover con su sismo.
// Three.js se descarga después de la página y solo si el equipo tiene WebGL 2; mientras tanto, o si no puede, queda una
// imagen fija. Los botones de abajo dan la misma información sin necesidad del 3D ni del ratón.

const nf = (n: number, d = 0) => n.toLocaleString("es-CO", { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (u: number) => `${nf(u * 100)} %`;
const cm = (mm: number) => nf(mm / 10, mm % 10 ? 1 : 0);
const FILAS: { tipo: Tipo; nombre: string }[] = [
  { tipo: "columna", nombre: "Columnas" },
  { tipo: "viga", nombre: "Vigas" },
];
const foco = "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500";

type Conexion = { saveData?: boolean };
const puede3D = () => {
  if ((navigator as Navigator & { connection?: Conexion }).connection?.saveData) return false;
  return !!document.createElement("canvas").getContext("webgl2");
};

function armado(s: Seleccion): string {
  if (s.tipo === "columna") {
    const c = EDIFICIO.columnas[s.piso - 1];
    return `${cm(c.cx)} × ${cm(c.cy)} cm, ${c.barras} barras n.º ${c.barra} y estribos n.º ${c.estribo} cada ${cm(c.s_centro)} cm`;
  }
  const v = EDIFICIO.vigas[s.piso - 1];
  return `${cm(v.b)} × ${cm(v.h)} cm, ${v.superiores} barras n.º ${v.barra} arriba, ${v.inferiores} abajo y estribos n.º ${v.estribo} cada ${cm(v.s_centro)} cm`;
}

export function Edificio3D() {
  const caja = useRef<HTMLDivElement>(null);
  const escena = useRef<Escena | null>(null);
  const [listo, setListo] = useState(false);
  const [modo, setModo] = useState<Modo>("concreto");
  const [sismo, setSismo] = useState<Direccion | null>(null);
  const [sel, setSel] = useState<Seleccion | null>(null);

  useEffect(() => {
    let vivo = true;
    if (!caja.current || !puede3D()) return;
    import("./escena3d")
      .then(({ crearEscena }) => {
        if (!vivo || !caja.current) return;
        const quieto = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        escena.current = crearEscena(caja.current, { quieto, alElegir: setSel });
        setListo(true);
      })
      .catch(() => undefined); // sin 3D queda la imagen fija: la portada no depende de esto
    return () => {
      vivo = false;
      escena.current?.destruir();
      escena.current = null;
      setListo(false);
    };
  }, []);

  useEffect(() => { if (listo) escena.current?.modo(modo); }, [listo, modo]);
  useEffect(() => { if (listo) escena.current?.sismo(sismo); }, [listo, sismo]);
  useEffect(() => { if (listo) escena.current?.seleccionar(sel); }, [listo, sel]);

  const e = EDIFICIO.entrada;
  return (
    <figure aria-label="Edificio de ejemplo diseñado por el motor" className="min-w-0">
      <div className="relative h-[20rem] sm:h-[27rem] lg:h-[29rem]">
        <Image
          src="/portada/edificio.webp"
          alt="Pórtico de concreto de cinco pisos en Barranquilla, con vigas y columnas coloreadas según qué tan exigidas están"
          fill
          priority
          sizes="(min-width: 1024px) 640px, 100vw"
          className={clsx("object-contain transition-opacity duration-500", listo && "opacity-0")}
        />
        <div ref={caja} className={clsx("absolute inset-0 transition-opacity duration-500", listo ? "opacity-100" : "opacity-0",
          // Con una pieza de cerca, el resto del edificio se desvanece hacia los bordes en vez de cortarse en seco.
          sel && "[mask-image:radial-gradient(ellipse_at_center,black_45%,transparent_72%)]")} />
      </div>

      {/* Qué se ve: color y movimiento */}
      <div className="mt-2 flex flex-wrap items-center justify-between gap-x-5 gap-y-3">
        <div role="group" aria-label="Pintar el edificio según" className="inline-flex rounded-lg border border-concrete-700 p-0.5">
          {([["concreto", "Concreto"], ["flexion", "Flexión"], ["cortante", "Cortante"]] as const).map(([id, texto]) => (
            <button key={id} type="button" aria-pressed={modo === id} onClick={() => setModo(id)}
              className={clsx("rounded-md px-3 py-1.5 text-sm transition", foco, modo === id ? "bg-navy-700 font-medium text-white" : "text-concrete-400 hover:text-navy-700")}>
              {texto}
            </button>
          ))}
        </div>
        {listo && (
          <div role="group" aria-label="Mover con el sismo de diseño" className="flex items-center gap-2 text-sm">
            <span className="text-concrete-400">Sismo</span>
            {(["x", "y"] as const).map((d) => (
              <button key={d} type="button" aria-pressed={sismo === d} onClick={() => setSismo(sismo === d ? null : d)}
                className={clsx("rounded-lg border px-3 py-1.5 transition", foco,
                  sismo === d ? "border-bronze-500 bg-bronze-500 font-medium text-white" : "border-concrete-700 text-concrete-300 hover:border-navy-300 hover:text-navy-700")}>
                en {d.toUpperCase()}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Cada piso, con su utilización; también es la forma de elegir sin ratón */}
      <div className="mt-4 space-y-1.5">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-concrete-400">
          <p>{modo === "concreto" ? "Resistencia usada, la mayor de cada pieza" : `Resistencia usada en ${modo === "flexion" ? "flexión" : "cortante"}`}</p>
          <p className="flex items-center gap-2">
            <span>{pct(RAMPA_DESDE)}</span>
            <span aria-hidden="true" className="h-1.5 w-20 rounded-full" style={{ background: `linear-gradient(90deg, ${RAMPA.join(", ")})` }} />
            <span>100 %</span>
          </p>
        </div>
        <div aria-hidden="true" className="grid grid-cols-[4.6rem_repeat(5,minmax(0,1fr))] gap-1.5 text-center text-xs text-concrete-500">
          <span />
          {Array.from({ length: PISOS }, (_, i) => <span key={i}>Piso {i + 1}</span>)}
        </div>
        {FILAS.map(({ tipo, nombre }) => (
          <div key={tipo} role="group" aria-label={`${nombre} por piso`} className="grid grid-cols-[4.6rem_repeat(5,minmax(0,1fr))] items-center gap-1.5">
            <span className="text-sm text-concrete-400">{nombre}</span>
            {Array.from({ length: PISOS }, (_, i) => i + 1).map((piso) => {
              const u = utilizacion({ tipo, piso }, modo);
              const activo = sel?.tipo === tipo && sel.piso === piso;
              return (
                <button key={piso} type="button" aria-pressed={activo} aria-label={`${nombre} del piso ${piso}, ${pct(u)}`}
                  onClick={() => setSel(activo ? null : { tipo, piso })}
                  className={clsx("rounded-md border px-1 pb-1.5 pt-1 text-center text-xs transition", foco,
                    activo ? "border-navy-700 bg-navy-50" : "border-concrete-700 hover:border-navy-300")}>
                  <span className="block text-sm font-medium tabular-nums text-concrete-100">{pct(u)}</span>
                  <span aria-hidden="true" className="mx-auto mt-1 block h-1 w-4/5 rounded-full" style={{ background: colorDe(u) }} />
                </button>
              );
            })}
          </div>
        ))}
      </div>

      <div aria-live="polite" className="mt-4 min-h-[9.5rem] border-t border-concrete-700 pt-4">
        {sel ? (
          <>
            <div className="flex items-baseline justify-between gap-3">
              <p className="font-semibold text-concrete-50">{sel.tipo === "columna" ? "Columnas" : "Vigas"} del piso {sel.piso}</p>
              <button type="button" onClick={() => setSel(null)} className={clsx("flex-shrink-0 text-sm text-navy-600 underline underline-offset-2 hover:text-navy-700", foco)}>
                Ver todo el edificio
              </button>
            </div>
            <p className="mt-1 text-sm text-concrete-400">{armado(sel)}. Las {elemento(sel).cantidad} del piso llevan lo mismo.</p>
            <dl className="mt-3 space-y-1.5">
              {elemento(sel).verificaciones.map((v) => (
                <div key={v.nombre} className="grid grid-cols-[1fr_auto] gap-x-4 text-sm sm:grid-cols-[13rem_1fr_auto]">
                  <dt className="text-concrete-300">{v.nombre}</dt>
                  <dd className="order-last col-span-2 text-xs text-concrete-500 sm:order-none sm:col-span-1 sm:text-sm">
                    {v.unidad && `${nf(v.demanda)} de ${nf(v.capacidad)} ${v.unidad}, `}NSR-10 {v.norma.split(" / ")[0]}
                  </dd>
                  <dd className="font-medium tabular-nums text-concrete-100">{pct(v.u)}</dd>
                </div>
              ))}
            </dl>
          </>
        ) : (
          <>
            <p className="font-semibold text-concrete-50">Este edificio lo diseñó el motor</p>
            <p className="mt-1 text-sm leading-relaxed text-concrete-400">
              Ejemplo de {PISOS} pisos y {nf(EDIFICIO.cantidades.area_m2)} m² en Barranquilla, suelo {e.perfil_suelo}, con sismo y viento
              de {nf(e.viento.v_m_s)} m/s. Vigas y columnas suman {nf(EDIFICIO.cantidades.concreto_m3)} m³ de concreto
              y {nf(EDIFICIO.cantidades.acero_kg / 1000, 1)} t de acero.{" "}
              {listo ? "Gíralo, o toca una viga o columna para ver su refuerzo." : "Elige un piso para ver su refuerzo."}
            </p>
          </>
        )}
      </div>
      <figcaption className="mt-3 text-xs leading-relaxed text-concrete-500">
        {sismo
          ? `Desplazamientos calculados para el sismo de diseño, aumentados ${AMPLIFICACION} veces: la cubierta se mueve ${nf(EDIFICIO.sismo.cubierta_mm[sismo])} mm. El ritmo es ilustrativo.`
          : "Prediseño de ejemplo, no apto para construir. El refuerzo dibujado no incluye ganchos, traslapos ni anclajes; losas y cimentación no están diseñadas."}
      </figcaption>
    </figure>
  );
}
