"use client";

import { useEffect, useMemo, useState } from "react";
import { Check, Cpu, X } from "lucide-react";
import clsx from "clsx";

// Calculadora de la portada (#210): la viga simplemente apoyada del motor de concreto, traducida a C++ y compilada a
// WebAssembly (apps/web/wasm/viga.cpp). Corre en el navegador, sin llamar al servidor. El CI comprueba en 77 casos (malla + fronteras) que
// da lo mismo que packages/motor-concreto/src/viga.py (wasm/paridad.test.mjs y test_paridad_viga_wasm.py).

type Calcular = (entrada: number[]) => Float64Array | null;

const VERIFICACIONES = [
  { corto: "flexión", nombre: "Flexión φMn ≥ Mu", unidad: "kN·m", norma: "C.10.2", decimales: 1 },
  { corto: "ductilidad", nombre: "Ductilidad εt ≥ 0,005", unidad: "", norma: "C.10.3.4", decimales: 4 },
  { corto: "acero mínimo", nombre: "Acero mínimo As ≥ As,mín", unidad: "mm²", norma: "C.10.5.1", decimales: 0 },
  { corto: "separación de barras", nombre: "Separación libre entre barras", unidad: "mm", norma: "C.7.6.1", decimales: 0 },
  { corto: "cortante", nombre: "Cortante φ(Vc + Vs) ≥ Vu", unidad: "kN", norma: "C.11.4.7.2", decimales: 1 },
  { corto: "límite de Vs", nombre: "Vs ≤ 0,66√f'c·b·d", unidad: "kN", norma: "C.11.4.7.9", decimales: 1 },
  { corto: "separación de estribos", nombre: "Separación de estribos", unidad: "mm", norma: "C.11.4.5.1", decimales: 0 },
  { corto: "estribo mínimo", nombre: "Estribo mínimo Av ≥ Av,mín", unidad: "mm²", norma: "C.11.4.6.3", decimales: 0 },
  { corto: "altura mínima", nombre: "Altura mínima h ≥ l/16", unidad: "mm", norma: "Tabla C.9.5(a)", decimales: 0 },
];

// Lo que no se mueve con los controles: estribos n.º 3 cada 150 mm de 2 ramas, recubrimiento 40 mm, fy = fyt = 420 MPa.
const ESTRIBO = 3, ESTRIBO_S = 150, RAMAS = 2, RECUBRIMIENTO = 40, FY = 420;

// ∞ solo para +Infinity (p. ej. la separación con una sola barra); un NaN o -∞ es un resultado inválido y se muestra «—».
const fmt = (x: number, dec: number) =>
  Number.isFinite(x)
    ? x.toLocaleString("es-CO", { minimumFractionDigits: dec, maximumFractionDigits: dec })
    : x === Infinity ? "∞" : "—";

// Si al redondear la demanda y la capacidad se ven iguales pero no lo son, se suben decimales hasta que se distingan
// (máximo 6): así nunca se lee «123,5 / 123,5» en una fila que no cumple (auditoría de Codex sobre F0).
export function decimalesComparacion(dem: number, cap: number, base: number): number {
  let d = base;
  while (d < 6 && dem !== cap && Number.isFinite(dem) && Number.isFinite(cap) && fmt(dem, d) === fmt(cap, d)) d++;
  return d;
}

// Dominio que admite la calculadora; lo mismo que permiten los controles. Se valida antes de cruzar al WASM, que
// recibe enteros de 32 bits y truncaría en silencio un 4,9 a 4.
const RANGOS = { luz: [2, 10], muerta: [0, 60], viva: [0, 40], b: [200, 500], h: [300, 900], n: [2, 8] } as const;
const BARRAS = [4, 5, 6, 7, 8], FCS = [21, 28, 35];
export function entradaValida(e: { luz: number; muerta: number; viva: number; b: number; h: number; n: number; barra: number; fc: number }) {
  const dentro = (x: number, [a, c]: readonly [number, number]) => Number.isFinite(x) && x >= a && x <= c;
  return dentro(e.luz, RANGOS.luz) && dentro(e.muerta, RANGOS.muerta) && dentro(e.viva, RANGOS.viva) &&
    dentro(e.b, RANGOS.b) && dentro(e.h, RANGOS.h) && dentro(e.n, RANGOS.n) && Number.isInteger(e.n) &&
    BARRAS.includes(e.barra) && FCS.includes(e.fc);
}

type EstadoMotor = { calcular: Calcular | null; error: boolean; reintentar: () => void };

function useViga(): EstadoMotor {
  const [calcular, setCalcular] = useState<Calcular | null>(null);
  const [error, setError] = useState(false);
  const [intento, setIntento] = useState(0);
  useEffect(() => {
    let vivo = true;
    setError(false);
    (async () => {
      const r = await fetch("/wasm/viga.wasm");
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const { instance } = await WebAssembly.instantiate(await r.arrayBuffer());
      const ex = instance.exports as unknown as {
        memory: WebAssembly.Memory;
        salida: () => number;
        verificar_viga: (...a: number[]) => number;
      };
      if (vivo)
        setCalcular(() => (entrada: number[]) =>
          ex.verificar_viga(...entrada) === 1 ? new Float64Array(ex.memory.buffer, ex.salida(), 6 + 3 * 9).slice() : null
        );
    })().catch(() => {
      if (vivo) setError(true);
    });
    return () => {
      vivo = false;
    };
  }, [intento]);
  return { calcular, error, reintentar: () => setIntento((i) => i + 1) };
}

function Control({
  etiqueta, valor, min, max, paso, unidad, onChange,
}: {
  etiqueta: string; valor: number; min: number; max: number; paso: number; unidad: string;
  onChange: (v: number) => void;
}) {
  return (
    <label className="block">
      <span className="flex items-baseline justify-between gap-3 text-xs">
        <span className="text-concrete-300">{etiqueta}</span>
        <span className="shrink-0 whitespace-nowrap font-mono tabular-nums text-concrete-50">
          {fmt(valor, paso < 1 ? 1 : 0)} {unidad}
        </span>
      </span>
      <input
        type="range"
        min={min}
        max={max}
        step={paso}
        value={valor}
        onChange={(e) => onChange(Number(e.target.value))}
        aria-valuetext={`${fmt(valor, paso < 1 ? 1 : 0)} ${unidad}`.trim()}
        className="mt-1.5 w-full accent-[#B4530C] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500"
      />
    </label>
  );
}

// Dibujo: la viga con su carga, el diagrama de momento y la sección con las barras. Todo sale de la salida del wasm.
function Dibujo({ luz, wu, Mu, phiMn, b, h, n, dBarra, cumpleFlexion }: {
  luz: number; wu: number; Mu: number; phiMn: number; b: number; h: number; n: number; dBarra: number;
  cumpleFlexion: boolean;
}) {
  const W = 520, x0 = 30, x1 = 400, yViga = 70;
  const escalaM = 90 / Math.max(Mu, phiMn, 1);
  const flechas = 11;
  const largoFlecha = Math.min(34, 8 + wu * 0.35);
  const parabola = Array.from({ length: 41 }, (_, i) => {
    const t = i / 40;
    const m = 4 * Mu * t * (1 - t);
    return `${x0 + t * (x1 - x0)},${yViga + 14 + m * escalaM}`;
  }).join(" ");
  const yCap = yViga + 14 + phiMn * escalaM;

  // Sección a escala (480 px por metro de alto como máximo)
  const esc = Math.min(110 / h, 70 / b);
  const sw = b * esc, sh = h * esc, sx = 440, sy = 30;
  const rBarra = Math.max(2.2, (dBarra / 2) * esc);
  const yBarras = sy + sh - (RECUBRIMIENTO + 9.5 + dBarra / 2) * esc;
  const xIni = sx + (RECUBRIMIENTO + 9.5 + dBarra / 2) * esc, xFin = sx + sw - (RECUBRIMIENTO + 9.5 + dBarra / 2) * esc;

  return (
    <svg viewBox={`0 0 ${W} 190`} className="w-full" role="img"
      aria-label={`Viga de ${fmt(luz, 1)} m con carga última ${fmt(wu, 1)} kN/m: momento último ${fmt(Mu, 1)} kN·m frente a resistencia ${fmt(phiMn, 1)} kN·m`}>
      {/* carga distribuida */}
      {Array.from({ length: flechas }, (_, i) => {
        const x = x0 + (i / (flechas - 1)) * (x1 - x0);
        return <line key={i} x1={x} x2={x} y1={yViga - 6 - largoFlecha} y2={yViga - 7} stroke="#C25A12" strokeWidth={1.4} markerEnd="url(#punta)" />;
      })}
      <line x1={x0} x2={x1} y1={yViga - 6 - largoFlecha} y2={yViga - 6 - largoFlecha} stroke="#C25A12" strokeWidth={1.4} />
      <text x={x0} y={yViga - 12 - largoFlecha} className="fill-[#93430A] text-[11px]">wu = {fmt(wu, 1)} kN/m</text>
      {/* viga y apoyos */}
      <rect x={x0} y={yViga - 5} width={x1 - x0} height={10} fill="#13294B" rx={1} />
      <path d={`M${x0} ${yViga + 5} l-8 12 h16 z`} fill="none" stroke="#13294B" strokeWidth={1.5} />
      <path d={`M${x1} ${yViga + 5} l-8 12 h16 z`} fill="none" stroke="#13294B" strokeWidth={1.5} />
      <text x={(x0 + x1) / 2} y={yViga + 30} textAnchor="middle" className="fill-[#56606B] text-[10px]">ℓ = {fmt(luz, 1)} m</text>
      {/* diagrama de momento y resistencia */}
      <polyline points={parabola} fill="#13294B14" stroke="#13294B" strokeWidth={1.4} />
      <line x1={x0} x2={x1} y1={yCap} y2={yCap} stroke={cumpleFlexion ? "#2E7D4F" : "#C0392B"} strokeDasharray="5 4" strokeWidth={1.4} />
      <text x={x1 + 4} y={yCap + 3} className={clsx("text-[10px]", cumpleFlexion ? "fill-[#2E7D4F]" : "fill-[#C0392B]")}>φMn</text>
      <text x={(x0 + x1) / 2} y={yViga + 14 + Mu * escalaM + 13} textAnchor="middle" className="fill-[#13294B] text-[10px]">
        Mu = {fmt(Mu, 1)} kN·m
      </text>
      {/* sección */}
      <rect x={sx} y={sy} width={sw} height={sh} fill="#EEF1F4" stroke="#13294B" strokeWidth={1.4} />
      <rect x={sx + RECUBRIMIENTO * esc} y={sy + RECUBRIMIENTO * esc} width={sw - 2 * RECUBRIMIENTO * esc}
        height={sh - 2 * RECUBRIMIENTO * esc} fill="none" stroke="#8A929C" strokeWidth={1} rx={2} />
      {Array.from({ length: n }, (_, i) => (
        <circle key={i} cx={n === 1 ? sx + sw / 2 : xIni + (i / (n - 1)) * (xFin - xIni)} cy={yBarras} r={rBarra} fill="#C25A12" />
      ))}
      <text x={sx + sw / 2} y={sy + sh + 14} textAnchor="middle" className="fill-[#56606B] text-[10px]">{b} × {h} mm</text>
      <defs>
        <marker id="punta" viewBox="0 0 6 6" refX="3" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0 0 L3 6 L6 0 z" fill="#C25A12" />
        </marker>
      </defs>
    </svg>
  );
}

// compacta: versión para Inicio con sesión (sin márgenes de página y con un texto más corto).
export function CalculadoraViga({ compacta = false }: { compacta?: boolean }) {
  const { calcular, error, reintentar } = useViga();
  const [luz, setLuz] = useState(5.5);
  const [muerta, setMuerta] = useState(10);
  const [viva, setViva] = useState(5);
  const [b, setB] = useState(300);
  const [h, setH] = useState(500);
  const [n, setN] = useState(4);
  const [barra, setBarra] = useState(5);
  const [fc, setFc] = useState(21);

  const r = useMemo(() => {
    if (!calcular || !entradaValida({ luz, muerta, viva, b, h, n, barra, fc })) return null;
    return calcular([b, h, n, barra, ESTRIBO, ESTRIBO_S, RAMAS, RECUBRIMIENTO, fc, FY, FY, muerta, viva, luz]);
  }, [calcular, b, h, n, barra, fc, muerta, viva, luz]);

  const dBarra = { 4: 12.7, 5: 15.9, 6: 19.1, 7: 22.2, 8: 25.4 }[barra] ?? 15.9;

  return (
    <section aria-labelledby="titulo-calculadora" className={compacta ? "" : "mx-auto max-w-6xl px-5 py-12"}>
      <div className={compacta ? "mb-3" : "mb-6 max-w-2xl"}>
        <h2 id="titulo-calculadora" className={compacta ? "text-base font-semibold text-navy-900" : "font-display text-3xl font-semibold text-navy-900"}>
          {compacta ? "Prueba el motor de vigas" : "Calcula una viga aquí mismo"}
        </h2>
        {compacta ? (
          <p className="mt-1 text-xs leading-relaxed text-concrete-400">
            Viga rectangular simplemente apoyada. Mueve la luz, las cargas o el refuerzo: el cálculo corre en tu navegador.
          </p>
        ) : (
          <p className="mt-2 text-sm leading-relaxed text-concrete-300">
            Mueve la luz, las cargas o el refuerzo. El cálculo corre en tu navegador: es el motor de vigas de StructAI
            escrito en C++ y compilado a WebAssembly, comprobado contra el motor original en Python en cada cambio. El
            modelo es una viga rectangular simplemente apoyada, con carga uniforme y una capa de barras inferiores.
          </p>
        )}
      </div>

      <div className={clsx("grid gap-6 rounded-2xl border border-concrete-700 bg-concrete-800", compacta ? "p-4 lg:grid-cols-[17rem_1fr]" : "p-5 lg:grid-cols-[17rem_1fr]")}>
        {/* En el celular: dibujo, controles y comprobaciones, para ver qué cambia al mover cada control. */}
        <div className="order-2 space-y-4 lg:order-none">
          <Control etiqueta="Luz" valor={luz} min={2} max={10} paso={0.1} unidad="m" onChange={setLuz} />
          <Control etiqueta="Carga muerta adicional" valor={muerta} min={0} max={60} paso={1} unidad="kN/m" onChange={setMuerta} />
          <Control etiqueta="Carga viva" valor={viva} min={0} max={40} paso={1} unidad="kN/m" onChange={setViva} />
          <Control etiqueta="Ancho b" valor={b} min={200} max={500} paso={25} unidad="mm" onChange={setB} />
          <Control etiqueta="Altura h" valor={h} min={300} max={900} paso={25} unidad="mm" onChange={setH} />
          <Control etiqueta="Barras inferiores" valor={n} min={2} max={8} paso={1} unidad="" onChange={setN} />
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-xs text-concrete-300">
              Barra n.º
              <select value={barra} onChange={(e) => setBarra(Number(e.target.value))}
                className="mt-1 w-full rounded-md border border-concrete-600 bg-concrete-950 px-2 py-1.5 text-sm text-concrete-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500">
                {[4, 5, 6, 7, 8].map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
            <label className="block text-xs text-concrete-300">
              f&apos;c
              <select value={fc} onChange={(e) => setFc(Number(e.target.value))}
                className="mt-1 w-full rounded-md border border-concrete-600 bg-concrete-950 px-2 py-1.5 text-sm text-concrete-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500">
                {[21, 28, 35].map((x) => <option key={x} value={x}>{x} MPa</option>)}
              </select>
            </label>
          </div>
          <p className="text-[11px] leading-snug text-concrete-500">
            Las cargas son de servicio. Fijos: estribos n.º 3 cada 150 mm, recubrimiento 40 mm, fy = 420 MPa. El motor suma el peso propio y
            toma la mayor de 1,4D y 1,2D + 1,6L. No incluye sismo, torsión ni deflexiones a largo plazo.
          </p>
        </div>

        <div className={clsx("min-w-0", r && !error ? "contents lg:block" : "order-1 lg:order-none")}>
          {error ? (
            <div role="alert" className="py-16 text-center text-sm text-concrete-400">
              <p>No se pudo cargar el motor de cálculo.</p>
              <button type="button" onClick={reintentar}
                className="mt-3 rounded-lg border border-concrete-600 px-3 py-1.5 text-xs text-concrete-200 transition hover:border-navy-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500">
                Reintentar
              </button>
            </div>
          ) : !r ? (
            <p className="py-16 text-center text-sm text-concrete-500">{calcular ? "Revisa las entradas." : "Cargando el motor…"}</p>
          ) : (
            <>
              <div className="order-1 min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p aria-live="polite" className={clsx("rounded-full px-3 py-1 text-xs font-semibold",
                  r[4] === 1 ? "bg-[#E3F2E9] text-[#1F5E3A]" : "bg-[#FBE4E1] text-[#8E2A1F]")}>
                  {r[4] === 1
                    ? "Cumple las comprobaciones aplicables de esta viga simplificada"
                    : `No cumple: ${VERIFICACIONES.filter((_, k) => r[6 + 3 * k + 2] === 0).map((v) => v.corto).join(", ")}`}
                </p>
                <p className="flex items-center gap-1 font-mono text-[11px] text-concrete-500">
                  <Cpu size={12} aria-hidden="true" /> calculado en tu navegador con C++ → WebAssembly
                </p>
              </div>
              <Dibujo luz={luz} wu={r[0]} Mu={r[1]} phiMn={r[7]} b={b} h={h} n={n} dBarra={dBarra} cumpleFlexion={r[8] === 1} />
              </div>
              <div className="order-3 min-w-0">
              <p className="mt-2 grid grid-cols-[auto_1fr] gap-x-2 text-[11px] text-concrete-500 sm:grid-cols-[auto_1fr_auto]">
                <span className="w-[13px]" aria-hidden="true" />
                <span>Comprobación</span>
                <span className="col-start-2 sm:col-start-auto sm:text-right">Demanda / capacidad</span>
              </p>
              <ul className="divide-y divide-concrete-700 text-xs">
                {VERIFICACIONES.map((v, k) => {
                  const [dem, cap, ok] = [r[6 + 3 * k], r[6 + 3 * k + 1], r[6 + 3 * k + 2]];
                  if (ok === -1)
                    return (
                      <li key={v.nombre} className="grid grid-cols-[auto_1fr] items-baseline gap-x-2 py-1.5 sm:grid-cols-[auto_1fr_auto]">
                        <span className="w-[13px] text-center text-concrete-500" aria-hidden="true">–</span>
                        <span className="text-concrete-300">{v.nombre}</span>
                        <span className="col-start-2 text-concrete-500 sm:col-start-auto sm:text-right">
                          No aplica: Vu ≤ φVc/2
                          <span className="ml-2 text-[#93430A]">{v.norma}</span>
                        </span>
                      </li>
                    );
                  const dec = decimalesComparacion(dem, cap, v.decimales);
                  return (
                    <li key={v.nombre} className="grid grid-cols-[auto_1fr] items-baseline gap-x-2 py-1.5 sm:grid-cols-[auto_1fr_auto]">
                      {ok === 1
                        ? <Check size={13} className="translate-y-0.5 text-[#2E7D4F]" aria-label="cumple" />
                        : <X size={13} className="translate-y-0.5 text-[#C0392B]" aria-label="no cumple" />}
                      <span className="text-concrete-100">{v.nombre}</span>
                      <span className="col-start-2 font-mono tabular-nums text-concrete-400 sm:col-start-auto sm:text-right">
                        {fmt(dem, dec)} / {fmt(cap, dec)} {v.unidad}
                        <span className="ml-2 text-[#93430A]">{v.norma}</span>
                      </span>
                    </li>
                  );
                })}
              </ul>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
