"use client";

import { useCallback, useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { Download, Link2, Loader2, Minus, Plus, Printer, Search } from "lucide-react";
import clsx from "clsx";
import { VisorEdificio } from "@/components/portada/Edificio3D";
import type { Escena } from "@/components/portada/escena3d";
import {
  LOSAS, MAX_PISOS, MAX_VANOS, PLANTILLAS, aEnlace, cantidadesCompletas, deEnlace, disenar, modeloDe, zonaSismica,
  type Diseno, type Losa, type Piso, type Proyecto,
} from "@/lib/edificio-api";
import SupuestosDelMotor from "@/components/SupuestosDelMotor";
import { descargarDxf, edificioDxf } from "@/lib/edificio-dxf";
import { imprimir, memoriaHtml } from "@/lib/memoria-html";

// Diseñador de edificios (#210): el ingeniero cambia luces, pisos y secciones; el motor diseña vigas, columnas y nudos, y aquí
// se ve el resultado en 3D, se comparan alternativas y se imprime la memoria. Ninguna cifra de ingeniería se calcula aquí.

const GUARDADO = "structai.edificio.proyecto";
const nf = (n: number, d = 0) => n.toLocaleString("es-CO", { minimumFractionDigits: d, maximumFractionDigits: d });
const foco = "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500";
const caja = "w-full rounded-lg border border-concrete-700 bg-white px-2.5 py-2 text-sm text-concrete-100 focus:border-navy-500 focus:outline-none focus:ring-1 focus:ring-navy-500";
const sutil = clsx("inline-flex min-h-9 items-center justify-center gap-2 rounded-lg border border-concrete-700 bg-white px-3 text-sm text-concrete-200 transition hover:border-navy-300 hover:text-navy-700 disabled:opacity-50", foco);

type Alternativa = { id: number; proyecto: Proyecto; diseno: Diseno };

/** Campo numérico que acepta coma o punto. Lo escrito se conserva; solo avisa hacia arriba cuando es un número. */
function Numero({ etiqueta, unidad, valor, alCambiar, oculta, ...rango }: {
  etiqueta: string; unidad?: string; valor: number; alCambiar: (n: number) => void; oculta?: boolean; min: number; max: number;
}) {
  const id = useId();
  const [texto, setTexto] = useState(nfSimple(valor));
  const n = leer(texto);
  // NaN y texto que no es un número son lo mismo: se deja lo que el usuario está escribiendo.
  useEffect(() => { setTexto((t) => ((leer(t) ?? NaN) === valor || (Number.isNaN(valor) && leer(t) === null) ? t : nfSimple(valor))); }, [valor]);
  const mal = n === null || n < rango.min || n > rango.max;
  return (
    <div className="min-w-0">
      <label htmlFor={id} className={oculta ? "sr-only" : "mb-1 block text-xs text-concrete-400"}>{etiqueta}{unidad && <span className="text-concrete-500"> ({unidad})</span>}</label>
      <input id={id} inputMode="decimal" value={texto} aria-invalid={mal} className={clsx(caja, "tabular-nums", mal && "border-red-600")}
        title={mal ? `Entre ${nfSimple(rango.min)} y ${nfSimple(rango.max)}` : undefined}
        onChange={(e) => { setTexto(e.target.value); const v = leer(e.target.value); alCambiar(v ?? NaN); }} />
      {mal && !oculta && <p className="mt-1 text-xs text-red-800">Entre {nfSimple(rango.min)} y {nfSimple(rango.max)}</p>}
    </div>
  );
}
const nfSimple = (n: number) => (Number.isFinite(n) ? String(n).replace(".", ",") : "");
const leer = (t: string): number | null => {
  const s = t.trim().replace(",", ".");
  return s !== "" && Number.isFinite(Number(s)) ? Number(s) : null;
};

function Grupo({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <fieldset className="border-t border-concrete-700 pt-4">
      <legend className="float-left mb-3 w-full text-sm font-semibold text-concrete-100">{titulo}</legend>
      <div className="clear-both space-y-3">{children}</div>
    </fieldset>
  );
}

function Luces({ nombre, valores, alCambiar }: { nombre: string; valores: number[]; alCambiar: (v: number[]) => void }) {
  return (
    <div role="group" aria-label={`Luces en ${nombre}`}>
      <div className="mb-1 flex items-center justify-between">
        <p className="text-xs text-concrete-400">Luces en {nombre} <span className="text-concrete-500">(m)</span></p>
        <Pasos que={`vano en ${nombre}`} n={valores.length} max={MAX_VANOS}
          alCambiar={(n) => alCambiar(n > valores.length ? [...valores, valores[valores.length - 1]] : valores.slice(0, n))} />
      </div>
      <div className="grid grid-cols-3 gap-2">
        {valores.map((v, i) => (
          <Numero key={i} oculta etiqueta={`Vano ${i + 1} en ${nombre}, metros`} valor={v} min={1} max={15} alCambiar={(n) => alCambiar(valores.map((x, k) => (k === i ? n : x)))} />
        ))}
      </div>
    </div>
  );
}

function Pasos({ que, n, max, alCambiar }: { que: string; n: number; max: number; alCambiar: (n: number) => void }) {
  const boton = clsx("grid h-8 w-8 place-items-center rounded-md border border-concrete-700 bg-white text-concrete-300 hover:border-navy-300 hover:text-navy-700 disabled:opacity-40", foco);
  return (
    <div className="flex items-center gap-1.5">
      <button type="button" className={boton} disabled={n <= 1} onClick={() => alCambiar(n - 1)} aria-label={`Quitar ${que}`}><Minus size={14} /></button>
      <span className="w-5 text-center text-sm tabular-nums text-concrete-100">{n}</span>
      <button type="button" className={boton} disabled={n >= max} onClick={() => alCambiar(n + 1)} aria-label={`Agregar ${que}`}><Plus size={14} /></button>
    </div>
  );
}

const enRango = (p: Proyecto) => {
  const r = (n: number, a: number, b: number) => Number.isFinite(n) && n >= a && n <= b;
  return [...p.luces_x_m, ...p.luces_y_m].every((l) => r(l, 1, 15)) && r(p.aa, 0.01, 0.5) && r(p.av, 0.01, 0.5) && r(p.fc_mpa, 17, 56) &&
    r(p.carga_muerta_kpa, 0, 50) && r(p.carga_viva_kpa, 0, 50) && (p.viento_m_s === null || r(p.viento_m_s, 1, 80)) &&
    p.pisos.every((q) => r(q.altura_m, 2, 6) && [q.columna_mm, q.viga_b_mm, q.viga_h_mm].every((s) => r(s, 200, 2000)));
};

function inicial(): Proyecto {
  const enlace = window.location.hash.match(/^#p=([\w-]+)$/);
  const deUrl = enlace && deEnlace(enlace[1]);
  if (deUrl) return deUrl;
  try {
    const guardado = localStorage.getItem(GUARDADO);
    const p = guardado && deEnlace(guardado);
    if (p) return p;
  } catch { /* sin almacenamiento local se empieza con el ejemplo */ }
  return PLANTILLAS[0].proyecto;
}

export default function Disenador() {
  const [p, setP] = useState<Proyecto>(inicial);
  const [alternativas, setAlternativas] = useState<Alternativa[]>([]);
  const [actual, setActual] = useState<Alternativa | null>(null);
  const [calculando, setCalculando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [zona, setZona] = useState<string | null>(null);
  const [buscando, setBuscando] = useState(false);
  const [copiado, setCopiado] = useState(false);
  const siguiente = useRef(1);
  const busqueda = useRef(0);
  const escena = useRef<Escena | null>(null);
  const cambiar = (parte: Partial<Proyecto>) => setP((q) => ({ ...q, ...parte }));
  const cambiarPiso = (i: number, parte: Partial<Piso>) => setP((q) => ({ ...q, pisos: q.pisos.map((x, k) => (k === i ? { ...x, ...parte } : x)) }));

  const correr = useCallback(async (q: Proyecto) => {
    setCalculando(true);
    setError(null);
    try {
      const alt = { id: siguiente.current++, proyecto: q, diseno: await disenar(q) };
      setActual(alt);
      setAlternativas((a) => [...a, alt].slice(-6));
      try { localStorage.setItem(GUARDADO, aEnlace(q)); } catch { /* sin almacenamiento local no se recuerda */ }
    } catch (e) {
      setError(e instanceof TypeError ? "No hay conexión con el motor. Revisa tu internet y vuelve a intentarlo." : (e as Error).message);
    } finally {
      setCalculando(false);
    }
  }, []);

  // Al entrar ya hay un edificio diseñado que tocar.
  const primera = useRef(true);
  useEffect(() => { if (primera.current) { primera.current = false; void correr(p); } }, [correr, p]);

  // Aa y Av son del municipio: al cambiarlo se borran, para no diseñar un lugar con la amenaza de otro.
  const cambiarLugar = (parte: { municipio: string } | { departamento: string }) => {
    busqueda.current++;
    setBuscando(false);
    setZona(null);
    cambiar({ ...parte, divipola: null, aa: NaN, av: NaN });
  };

  const buscarZona = async () => {
    const esta = ++busqueda.current;
    setBuscando(true);
    setZona(null);
    try {
      const z = await zonaSismica(p.municipio, p.departamento);
      if (esta !== busqueda.current) return; // el lugar cambió mientras respondía
      cambiar({ municipio: z.municipio, departamento: z.departamento, divipola: z.codigo_dane, aa: z.aa, av: z.av, capacidad: z.capacidad_minima });
      setZona(`${z.municipio}, ${z.departamento}: amenaza ${z.zona.toLowerCase()}, capacidad mínima ${z.capacidad_minima} (Apéndice A-4).`);
    } catch (e) {
      if (esta === busqueda.current) setZona((e as Error).message);
    } finally {
      if (esta === busqueda.current) setBuscando(false);
    }
  };

  const modelo = useMemo(() => (actual ? modeloDe(actual.proyecto, actual.diseno) : null), [actual]);
  const alEscena = useCallback((e: Escena | null) => { escena.current = e; }, []);
  const cambiado = !!actual && JSON.stringify(actual.proyecto) !== JSON.stringify(p);
  const valido = enRango(p);
  // Lo que se imprime o se comparte es siempre lo que está en pantalla.
  const alDia = !!actual && !cambiado && !calculando;

  const compartir = async () => {
    if (!actual) return;
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/edificio#p=${aEnlace(actual.proyecto)}`);
      setCopiado(true);
      setTimeout(() => setCopiado(false), 2500);
    } catch {
      setError("No se pudo copiar el enlace. Revisa los permisos del portapapeles del navegador.");
    }
  };

  const v = actual?.diseno.valor;
  // Las fallas ya se listan aparte; aquí van las comprobaciones que quedan pendientes aunque «cumpla».
  const avisos = (actual?.diseno.advertencias ?? []).filter((a) => !a.startsWith("NO CUMPLE"));
  const completo = !!actual && cantidadesCompletas(actual.diseno);
  return (
    <div className="mx-auto max-w-[90rem] px-4 py-6 lg:px-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">Diseña un edificio</h1>
          <p className="mt-1 max-w-2xl text-sm text-concrete-400">
            Pórticos de concreto de hasta {MAX_PISOS} pisos. Tú pones luces y secciones; el motor diseña el refuerzo de vigas y columnas con la NSR-10, y revisa los nudos en DMO y DES.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={sutil} disabled={!alDia} onClick={compartir}><Link2 size={15} aria-hidden /> {copiado ? "Enlace copiado" : "Copiar enlace"}</button>
          <button type="button" className={sutil} disabled={!alDia}
            onClick={() => actual && imprimir(memoriaHtml(actual.proyecto.nombre, `${actual.proyecto.municipio}, ${actual.proyecto.departamento}`, actual.diseno, escena.current?.foto() ?? null))}>
            <Printer size={15} aria-hidden /> Imprimir memoria
          </button>
          <button type="button" className={sutil} disabled={!alDia || !v?.cumple || !completo} title={v && !v.cumple ? "Disponible cuando el edificio cumpla" : undefined}
            onClick={() => modelo && actual && descargarDxf(edificioDxf(modelo, actual.proyecto.nombre, `${actual.proyecto.municipio}, ${actual.proyecto.departamento}`, avisos), actual.proyecto.nombre)}>
            <Download size={15} aria-hidden /> Descargar DXF
          </button>
        </div>
      </header>

      <div className="mt-6 grid gap-8 lg:grid-cols-[20rem_minmax(0,1fr)] xl:grid-cols-[22rem_minmax(0,1fr)]">
        {/* ── Datos ── */}
        <form id="datos-edificio" className="order-2 scroll-mt-4 space-y-5 lg:order-1" onSubmit={(e) => { e.preventDefault(); if (valido) void correr(p); }}>
          <div>
            <p className="mb-2 text-xs text-concrete-400">Empezar desde un ejemplo</p>
            <div className="flex flex-wrap gap-2">
              {PLANTILLAS.map((t) => (
                <button key={t.id} type="button" className={sutil} disabled={calculando} onClick={() => { busqueda.current++; setBuscando(false); setP(t.proyecto); setZona(null); void correr(t.proyecto); }}>{t.nombre}</button>
              ))}
            </div>
          </div>

          <Grupo titulo="Proyecto">
            <label className="block text-xs text-concrete-400">Nombre
              <input className={clsx(caja, "mt-1")} maxLength={120} value={p.nombre} onChange={(e) => cambiar({ nombre: e.target.value })} />
            </label>
            <div className="grid grid-cols-2 gap-2">
              <label className="block text-xs text-concrete-400">Municipio
                <input className={clsx(caja, "mt-1")} maxLength={80} value={p.municipio} onChange={(e) => cambiarLugar({ municipio: e.target.value })} />
              </label>
              <label className="block text-xs text-concrete-400">Departamento
                <input className={clsx(caja, "mt-1")} maxLength={80} value={p.departamento} onChange={(e) => cambiarLugar({ departamento: e.target.value })} />
              </label>
            </div>
            <button type="button" className={clsx(sutil, "w-full")} disabled={buscando || !p.municipio.trim()} onClick={buscarZona}>
              {buscando ? <Loader2 size={15} className="animate-spin" aria-hidden /> : <Search size={15} aria-hidden />} Traer amenaza sísmica
            </button>
            {(zona || !p.divipola) && (
              <p role="status" className="text-xs text-concrete-400">{zona ?? "Cambiaste el lugar: trae su amenaza sísmica o escribe Aa y Av."}</p>
            )}
            <div className="grid grid-cols-3 gap-2">
              <Numero etiqueta="Aa" valor={p.aa} min={0.01} max={0.5} alCambiar={(aa) => cambiar({ aa })} />
              <Numero etiqueta="Av" valor={p.av} min={0.01} max={0.5} alCambiar={(av) => cambiar({ av })} />
              <label className="block text-xs text-concrete-400">Capacidad
                <select className={clsx(caja, "mt-1")} value={p.capacidad} onChange={(e) => cambiar({ capacidad: e.target.value as Proyecto["capacidad"] })}>
                  {["DMI", "DMO", "DES"].map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <label className="block text-xs text-concrete-400">Perfil de suelo
                <select className={clsx(caja, "mt-1")} value={p.perfil_suelo} onChange={(e) => cambiar({ perfil_suelo: e.target.value as Proyecto["perfil_suelo"] })}>
                  {["A", "B", "C", "D", "E"].map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
              <label className="block text-xs text-concrete-400">Grupo de uso
                <select className={clsx(caja, "mt-1")} value={p.grupo_uso} onChange={(e) => cambiar({ grupo_uso: e.target.value as Proyecto["grupo_uso"] })}>
                  {["I", "II", "III", "IV"].map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
            </div>
          </Grupo>

          <Grupo titulo="Planta">
            <Luces nombre="X" valores={p.luces_x_m} alCambiar={(luces_x_m) => cambiar({ luces_x_m })} />
            <Luces nombre="Y" valores={p.luces_y_m} alCambiar={(luces_y_m) => cambiar({ luces_y_m })} />
          </Grupo>

          <Grupo titulo="Pisos y secciones">
            <div className="flex items-center justify-between">
              <p className="text-xs text-concrete-400">Altura en metros; columna cuadrada y viga en centímetros</p>
              <Pasos que="piso" n={p.pisos.length} max={MAX_PISOS} alCambiar={(n) => cambiar({ pisos: n > p.pisos.length ? [...p.pisos, { ...p.pisos[p.pisos.length - 1] }] : p.pisos.slice(0, n) })} />
            </div>
            <div className="grid grid-cols-[2.4rem_repeat(4,minmax(0,1fr))] items-center gap-1.5 text-xs text-concrete-500">
              <span>Piso</span><span>Altura</span><span>Columna</span><span>Viga b</span><span>Viga h</span>
              {p.pisos.map((q, i) => ({ q, i })).reverse().map(({ q, i }) => (
                <div key={i} className="contents">
                  <span className="text-sm tabular-nums text-concrete-200">{i + 1}</span>
                  <Numero oculta etiqueta={`Altura del piso ${i + 1}, metros`} valor={q.altura_m} min={2} max={6} alCambiar={(altura_m) => cambiarPiso(i, { altura_m })} />
                  <Numero oculta etiqueta={`Lado de las columnas del piso ${i + 1}, centímetros`} valor={q.columna_mm / 10} min={20} max={200} alCambiar={(n) => cambiarPiso(i, { columna_mm: Math.round(n * 10) })} />
                  <Numero oculta etiqueta={`Ancho de las vigas del piso ${i + 1}, centímetros`} valor={q.viga_b_mm / 10} min={20} max={200} alCambiar={(n) => cambiarPiso(i, { viga_b_mm: Math.round(n * 10) })} />
                  <Numero oculta etiqueta={`Altura de las vigas del piso ${i + 1}, centímetros`} valor={q.viga_h_mm / 10} min={20} max={200} alCambiar={(n) => cambiarPiso(i, { viga_h_mm: Math.round(n * 10) })} />
                </div>
              ))}
            </div>
          </Grupo>

          <Grupo titulo="Cargas y concreto">
            <div className="grid grid-cols-2 gap-2">
              <Numero etiqueta="Carga muerta" unidad="kN/m²" valor={p.carga_muerta_kpa} min={0} max={50} alCambiar={(carga_muerta_kpa) => cambiar({ carga_muerta_kpa })} />
              <Numero etiqueta="Carga viva" unidad="kN/m²" valor={p.carga_viva_kpa} min={0} max={50} alCambiar={(carga_viva_kpa) => cambiar({ carga_viva_kpa })} />
              <Numero etiqueta="f'c" unidad="MPa" valor={p.fc_mpa} min={17} max={56} alCambiar={(fc_mpa) => cambiar({ fc_mpa })} />
              {p.viento_m_s !== null && <Numero etiqueta="Viento" unidad="m/s" valor={p.viento_m_s} min={1} max={80} alCambiar={(viento_m_s) => cambiar({ viento_m_s })} />}
            </div>
            <label className="block text-xs text-concrete-400">Losa
              <select className={clsx(caja, "mt-1")} value={p.losa ?? ""} onChange={(e) => cambiar({ losa: (e.target.value || null) as Losa | null })}>
                <option value="">Sin definir</option>
                {Object.entries(LOSAS).map(([k, nombre]) => <option key={k} value={k}>{nombre}</option>)}
              </select>
            </label>
            <p className="text-xs text-concrete-500">Las viguetas cargan solo las vigas perpendiculares a ellas. Sin definir, se supone maciza en dos direcciones.</p>
            <p className="text-xs text-concrete-500">La carga muerta incluye losa, acabados y muros; el peso de vigas y columnas lo suma el motor.</p>
            <label className="flex min-h-8 items-center gap-2 text-sm text-concrete-300">
              <input type="checkbox" className="h-4 w-4 accent-[#13294B]" checked={p.viento_m_s !== null} onChange={(e) => cambiar({ viento_m_s: e.target.checked ? 36 : null })} />
              Evaluar viento (velocidad básica de la Fig. B.6.4-1, exposición C)
            </label>
          </Grupo>

          <div className="sticky bottom-[4.5rem] z-10 -mx-2 border-t border-concrete-700 bg-concrete-900 px-2 py-3 md:bottom-0">
            <button type="submit" disabled={calculando || !valido}
              className={clsx("flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-bronze-500 px-4 text-sm font-semibold text-white transition hover:bg-bronze-600 disabled:opacity-60", foco)}>
              {calculando && <Loader2 size={16} className="animate-spin" aria-hidden />}
              {calculando ? "Diseñando…" : "Diseñar"}
            </button>
          </div>
        </form>

        {/* ── Resultado ── */}
        <div className="order-1 flex min-w-0 flex-col lg:order-2">
          <a href="#datos-edificio" className={clsx(sutil, "mb-4 inline-flex w-full items-center justify-center lg:hidden")}>Cambiar los datos del edificio</a>
          {error && <p role="alert" className="mb-4 rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</p>}
          {v && actual && modelo ? (
            <>
              {/* En el celular se ve primero el edificio y debajo sus números. */}
              <section aria-label="Resultado" className={clsx("order-1 mb-5 mt-6 lg:order-none lg:mt-0 transition-opacity", (calculando || cambiado) && "opacity-60")}>
                <p className={clsx("text-lg font-semibold", v.cumple ? "text-green-800" : "text-red-800")}>
                  {v.cumple ? "Cumple lo que el motor verifica" : `No cumple: ${v.fallas.length} ${v.fallas.length === 1 ? "falla" : "fallas"}`}
                </p>
                {!v.cumple && <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-red-800">{v.fallas.slice(0, 5).map((f) => <li key={f}>{f}</li>)}</ul>}
                <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3 2xl:grid-cols-5">
                  {[
                    ["Deriva", `${nf(v.deriva.uso_max * 100)} %`, "del límite"],
                    ...(completo ? [
                    ["Concreto", `${nf(v.cantidades.concreto_m3, 1)} m³`, `${nf(v.cantidades.concreto_m3 / v.cantidades.area_construida_m2, 2)} m³/m²`],
                    ["Acero", `${nf(v.cantidades.acero_kg / 1000, 1)} t`, `${nf(v.cantidades.acero_kg / v.cantidades.area_construida_m2, 1)} kg/m²`],
                    ["Material", `$${nf(v.cantidades.costo_cop / 1e6, 1)} M`, "sin mano de obra"],
                    ["CO₂ equivalente", `${nf(v.cantidades.co2_kg / 1000, 1)} t`, `${nf(v.cantidades.co2_kg / v.cantidades.area_construida_m2)} kg/m²`],
                    ] : []),
                  ].map(([k, x, s]) => (
                    <div key={k} className="border-l-2 border-navy-200 pl-3">
                      <dt className="text-xs text-concrete-500">{k}</dt>
                      <dd className="whitespace-nowrap text-xl font-semibold tabular-nums text-navy-900">{x}</dd>
                      <dd className="text-xs text-concrete-500">{s}</dd>
                    </div>
                  ))}
                </dl>
                <p className="mt-3 text-xs text-concrete-500">
                  {completo
                    ? "Cantidades de vigas y columnas, sin losas ni cimentación. El acero no incluye traslapos ni desarrollos: cuenta entre 5 y 15 % más."
                    : "Las cantidades aparecen cuando todas las vigas y columnas tienen un diseño que cumple."}
                </p>
                {actual && <div className="mt-4"><SupuestosDelMotor datos={actual.diseno} /></div>}
                {avisos.length > 0 && (
                  <details className="mt-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950">
                    <summary className={clsx("cursor-pointer font-semibold", foco)}>Por revisar: {avisos.length} {avisos.length === 1 ? "advertencia" : "advertencias"} del motor</summary>
                    <ul className="mt-2 list-disc space-y-1 pl-5 leading-relaxed">{avisos.map((a) => <li key={a}>{a}</li>)}</ul>
                  </details>
                )}
                <details className="mt-3 text-sm text-concrete-300">
                  <summary className={clsx("cursor-pointer text-navy-600 underline underline-offset-2", foco)}>Qué no verifica el motor</summary>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-xs leading-relaxed text-concrete-400">{v.memoria.no_verifica.map((a) => <li key={a}>{a}</li>)}</ul>
                </details>
              </section>
              {cambiado && !calculando && <p role="status" className="mb-3 text-sm text-bronze-300">Cambiaste los datos. Pulsa «Diseñar» para actualizar el edificio.</p>}
              <VisorEdificio
                modelo={modelo}
                alEscena={alEscena}
                etiqueta="Tu edificio en 3D"
                pie="Prediseño: no apto para construir sin la revisión y la firma del ingeniero responsable. El refuerzo dibujado no incluye ganchos, traslapos ni anclajes; losas y cimentación no están diseñadas."
                resumen={(listo) => (
                  <>
                    <p className="font-semibold text-concrete-50">{actual.proyecto.nombre || "Tu edificio"}</p>
                    <p className="mt-1 text-sm leading-relaxed text-concrete-400">
                      {actual.proyecto.pisos.length} {actual.proyecto.pisos.length === 1 ? "piso" : "pisos"} y {nf(v.cantidades.area_construida_m2)} m² en {actual.proyecto.municipio}.{" "}
                      {listo ? "Gíralo, o toca una viga o columna para ver su refuerzo." : "Elige un piso para ver su refuerzo."}
                    </p>
                  </>
                )}
              />
            </>
          ) : (
            <div className="grid min-h-[26rem] place-items-center rounded-2xl border border-concrete-700 bg-white px-6 text-center text-sm text-concrete-400">
              {calculando ? <span className="flex items-center gap-2"><Loader2 size={18} className="animate-spin" aria-hidden /> Diseñando el edificio…</span> : "Pulsa «Diseñar» para ver tu edificio."}
            </div>
          )}

          {alternativas.length > 1 && (
            <section aria-labelledby="titulo-alternativas" className="order-2 mt-8 lg:order-none border-t border-concrete-700 pt-6">
              <h2 id="titulo-alternativas" className="text-lg font-semibold text-concrete-50">Compara tus alternativas</h2>
              <p className="mt-1 text-sm text-concrete-400">Cada diseño de esta visita. Elige uno para volver a verlo.</p>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full min-w-[40rem] text-left text-sm">
                  <thead className="text-xs text-concrete-500">
                    <tr>{["Alternativa", "Cumple", "Deriva", "Concreto", "Acero", "Material", "CO₂"].map((h) => <th key={h} scope="col" className="py-2 pr-4 font-medium">{h}</th>)}</tr>
                  </thead>
                  <tbody className="divide-y divide-concrete-700 border-y border-concrete-700 tabular-nums text-concrete-200">
                    {alternativas.map((a) => {
                      const x = a.diseno.valor;
                      return (
                        <tr key={a.id} className={a.id === actual?.id ? "bg-navy-50" : undefined}>
                          <th scope="row" className="py-2 pr-4 font-normal">
                            <button type="button" aria-pressed={a.id === actual?.id} onClick={() => { busqueda.current++; setBuscando(false); setZona(null); setActual(a); setP(a.proyecto); }}
                              className={clsx("min-h-8 text-left text-navy-600 underline underline-offset-2 hover:text-navy-900", foco)}>
                              {a.id}. {a.proyecto.pisos.length} pisos, columna {nf(a.proyecto.pisos[0].columna_mm / 10)} cm, viga {nf(a.proyecto.pisos[0].viga_b_mm / 10)} × {nf(a.proyecto.pisos[0].viga_h_mm / 10)} cm
                            </button>
                          </th>
                          <td className={clsx("pr-4", x.cumple ? "text-green-800" : "font-medium text-red-800")}>{x.cumple ? "Sí" : "No"}</td>
                          <td className="pr-4">{nf(x.deriva.uso_max * 100)} %</td>
                          {cantidadesCompletas(a.diseno) ? (
                            <>
                              <td className="pr-4">{nf(x.cantidades.concreto_m3, 1)} m³</td>
                              <td className="pr-4">{nf(x.cantidades.acero_kg / 1000, 1)} t</td>
                              <td className="pr-4">${nf(x.cantidades.costo_cop / 1e6, 1)} M</td>
                              <td>{nf(x.cantidades.co2_kg / 1000, 1)} t</td>
                            </>
                          ) : <td colSpan={4} className="text-concrete-500">Faltan piezas por diseñar</td>}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
