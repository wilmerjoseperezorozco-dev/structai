"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import clsx from "clsx";
import { AMPLIFICACION, EDIFICIO, MODELO_PORTADA, NO_CUMPLE, RAMPA, RAMPA_DESDE, colorDe, elemento, utilizacion } from "./edificio";
import type { Direccion, ModeloEdificio, Modo, Seleccion, Tipo } from "./edificio";
import type { Escena } from "./escena3d";

// Visor de un edificio diseñado por el motor (#210): se puede girar, tocar y mover con su sismo. VisorEdificio sirve para
// cualquier edificio (portada y diseñador); Edificio3D es el de la portada.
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

/** Dos separaciones: la de los extremos (zona de confinamiento) y la del centro. Decir solo una haría armar mal la otra. */
const estribos = (barra: string, extremos: number, centro: number, lo?: number) =>
  `estribos n.º ${barra} cada ${cm(extremos)} cm` + (extremos === centro ? "" : ` en los extremos${lo ? ` (${cm(lo)} cm junto a cada nudo)` : ""} y cada ${cm(centro)} cm en el centro`);

function armado(m: ModeloEdificio, s: Seleccion): string {
  if (s.tipo === "columna") {
    const c = m.columnas[s.piso - 1];
    return `${cm(c.cx)} × ${cm(c.cy)} cm, ${c.barras} barras n.º ${c.barra} y ${estribos(c.estribo, c.s_extremos, c.s_centro, c.lo)}`;
  }
  const v = m.vigas[s.piso - 1];
  return `${cm(v.b)} × ${cm(v.h)} cm, ${v.superiores} barras n.º ${v.barra} arriba, ${v.inferiores} abajo y ${estribos(v.estribo, v.s_extremos, v.s_centro)}`;
}

type Props = {
  modelo: ModeloEdificio;
  etiqueta: string;
  /** Imagen mientras carga el 3D, o si el equipo no puede con él. */
  imagen?: { src: string; alt: string };
  /** Texto cuando no hay ninguna pieza elegida. */
  resumen: (listo: boolean) => ReactNode;
  pie: string;
  /** Recibe la escena cuando está lista, y null al cerrarse. */
  alEscena?: (e: Escena | null) => void;
};

export function VisorEdificio({ modelo, etiqueta, imagen, resumen, pie, alEscena }: Props) {
  const PISOS = modelo.columnas.length;
  const caja = useRef<HTMLDivElement>(null);
  const escena = useRef<Escena | null>(null);
  const aviso = useRef(alEscena);
  aviso.current = alEscena;
  // Número de la escena lista, 0 si no hay. Con un sí/no, dos diseños seguidos quedarían en el mismo valor y la escena nueva no
  // recibiría el color ni el sismo elegidos.
  const [version, setVersion] = useState(0);
  const cuenta = useRef(0);
  const listo = version > 0;
  const [modo, setModo] = useState<Modo>("concreto");
  const [sismo, setSismo] = useState<Direccion | null>(null);
  const [elegida, setSel] = useState<Seleccion | null>(null);
  // Un diseño nuevo puede tener menos pisos: la selección anterior se suelta antes de dibujar, no después.
  const sel = elegida && elegida.piso <= modelo.columnas.length ? elegida : null;
  const [sin3D, setSin3D] = useState(false);

  useEffect(() => {
    let vivo = true;
    if (!caja.current) return;
    if (!puede3D()) { setSin3D(true); return; }
    import("./escena3d")
      .then(({ crearEscena }) => {
        if (!vivo || !caja.current) return;
        const quieto = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        escena.current = crearEscena(caja.current, modelo, { quieto, alElegir: setSel });
        setVersion(++cuenta.current);
        aviso.current?.(escena.current);
      })
      .catch(() => { if (vivo) setSin3D(true); }); // sin 3D quedan la imagen fija y los botones por piso
    return () => {
      vivo = false;
      escena.current?.destruir();
      aviso.current?.(null);
      escena.current = null;
      setVersion(0);
      setSel(null);
    };
  }, [modelo]);

  useEffect(() => { if (version) escena.current?.modo(modo); }, [version, modo]);
  useEffect(() => { if (version) escena.current?.sismo(sismo); }, [version, sismo]);
  useEffect(() => { if (version) escena.current?.seleccionar(sel); }, [version, sel]);

  const columnasRejilla = { gridTemplateColumns: `4.6rem repeat(${PISOS}, minmax(3.1rem, 1fr))` };
  return (
    <figure aria-label={etiqueta} className="min-w-0">
      <div className="relative h-[20rem] sm:h-[27rem] lg:h-[29rem]">
        {imagen ? (
          <Image src={imagen.src} alt={imagen.alt} fill priority sizes="(min-width: 1024px) 640px, 100vw"
            className={clsx("object-contain transition-opacity duration-500", listo && "opacity-0")} />
        ) : !listo && (
          <p className="absolute inset-0 grid place-items-center px-6 text-center text-sm text-concrete-500">
            {sin3D ? "Este equipo no puede mostrar el 3D. Los resultados por piso están abajo." : "Dibujando el edificio…"}
          </p>
        )}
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
        {listo && modelo.sismo && (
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
      <div className="mt-4 space-y-1.5 overflow-x-auto pb-1">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-concrete-400">
          <p>{modo === "concreto" ? "Resistencia usada, la mayor de cada pieza" : `Resistencia usada en ${modo === "flexion" ? "flexión" : "cortante"}`}</p>
          <p className="flex items-center gap-2">
            <span>{pct(RAMPA_DESDE)}</span>
            <span aria-hidden="true" className="h-1.5 w-20 rounded-full" style={{ background: `linear-gradient(90deg, ${RAMPA.join(", ")})` }} />
            <span>100 %</span>
          </p>
        </div>
        <div aria-hidden="true" style={columnasRejilla} className="grid gap-1.5 text-center text-xs text-concrete-500">
          <span />
          {Array.from({ length: PISOS }, (_, i) => <span key={i}>Piso {i + 1}</span>)}
        </div>
        {FILAS.map(({ tipo, nombre }) => (
          <div key={tipo} role="group" aria-label={`${nombre} por piso`} style={columnasRejilla} className="grid items-center gap-1.5">
            <span className="text-sm text-concrete-400">{nombre}</span>
            {Array.from({ length: PISOS }, (_, i) => i + 1).map((piso) => {
              const u = utilizacion(modelo, { tipo, piso }, modo);
              const activo = sel?.tipo === tipo && sel.piso === piso;
              return (
                <button key={piso} type="button" aria-pressed={activo} aria-label={`${nombre} del piso ${piso}, ${u === null ? "no cumple" : pct(u)}`}
                  onClick={() => setSel(activo ? null : { tipo, piso })}
                  className={clsx("rounded-md border px-1 pb-1.5 pt-1 text-center text-xs transition", foco,
                    activo ? "border-navy-700 bg-navy-50" : "border-concrete-700 hover:border-navy-300")}>
                  <span className={clsx("block text-sm font-medium tabular-nums", u === null ? "text-red-800" : "text-concrete-100")}>{u === null ? "No" : pct(u)}</span>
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
            {elemento(modelo, sel).cumple ? (
              <p className="mt-1 text-sm text-concrete-400">{armado(modelo, sel)}. Las {elemento(modelo, sel).cantidad} del piso llevan lo mismo.</p>
            ) : (
              <p className="mt-1 text-sm" style={{ color: NO_CUMPLE }}>
                Con esta sección ningún refuerzo cumple. Aumenta la sección de {sel.tipo === "columna" ? "la columna" : "la viga"} y vuelve a diseñar.
              </p>
            )}
            <dl className="mt-3 space-y-1.5">
              {elemento(modelo, sel).verificaciones.map((v) => (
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
          resumen(listo)
        )}
      </div>
      <figcaption className="mt-3 text-xs leading-relaxed text-concrete-500">
        {sismo
          ? `Desplazamientos calculados para el sismo de diseño, aumentados ${AMPLIFICACION} veces: la cubierta se mueve ${nf(modelo.sismo?.cubierta_mm[sismo] ?? 0)} mm. El ritmo es ilustrativo.`
          : pie}
      </figcaption>
    </figure>
  );
}

export function Edificio3D() {
  const e = EDIFICIO.entrada;
  return (
    <VisorEdificio
      modelo={MODELO_PORTADA}
      etiqueta="Edificio de ejemplo diseñado por el motor"
      imagen={{ src: "/portada/edificio.webp", alt: "Pórtico de concreto de cinco pisos en Barranquilla, con vigas y columnas coloreadas según qué tan exigidas están" }}
      pie="Prediseño de ejemplo, no apto para construir. El refuerzo dibujado no incluye ganchos, traslapos ni anclajes; losas y cimentación no están diseñadas."
      resumen={(listo) => (
        <>
          <p className="font-semibold text-concrete-50">Este edificio lo diseñó el motor</p>
          <p className="mt-1 text-sm leading-relaxed text-concrete-400">
            Ejemplo de {EDIFICIO.columnas.length} pisos y {nf(EDIFICIO.cantidades.area_m2)} m² en Barranquilla, suelo {e.perfil_suelo}, con
            sismo y viento de {nf(e.viento.v_m_s)} m/s. Vigas y columnas suman {nf(EDIFICIO.cantidades.concreto_m3)} m³ de concreto
            y {nf(EDIFICIO.cantidades.acero_kg / 1000, 1)} t de acero.{" "}
            {listo ? "Gíralo, o toca una viga o columna para ver su refuerzo." : "Elige un piso para ver su refuerzo."}{" "}
            <Link href="/edificio" className={clsx("font-medium text-navy-600 underline underline-offset-2 hover:text-navy-700", foco)}>
              Diseña el tuyo
            </Link>
          </p>
        </>
      )}
    />
  );
}
