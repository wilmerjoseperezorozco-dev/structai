"use client";

import { useRef, useState } from "react";
import { Loader2, Plus, Trash2, AlertTriangle } from "lucide-react";
import {
  priorizarVivienda,
  type GrupoVivienda,
  type ObraGrupo,
  type OpcionIntervencion,
  type PriorizacionRespuesta,
} from "@/lib/priorizacion-api";

// Ejemplo inicial: dos barrios ficticios. Los índices de riesgo los declara quien usa el motor (#378).
const GRUPOS_EJEMPLO: GrupoVivienda[] = [
  {
    id: "mamposteria-1-piso", zona: "Barrio A", viviendas: 40, ocupantes_por_vivienda: 4, riesgo_base: 0.6,
    opciones: [
      { nombre: "reforzamiento parcial", costo_por_vivienda: 8_000_000, riesgo_residual: 0.35 },
      { nombre: "reforzamiento completo", costo_por_vivienda: 18_000_000, riesgo_residual: 0.1 },
    ],
  },
  {
    id: "mamposteria-2-pisos", zona: "Barrio B", viviendas: 25, ocupantes_por_vivienda: 6, riesgo_base: 0.5,
    opciones: [{ nombre: "reforzamiento completo", costo_por_vivienda: 30_000_000, riesgo_residual: 0.1 }],
  },
];

const cop = (v: number) => v.toLocaleString("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });
const num = (v: number, d = 2) => v.toLocaleString("es-CO", { maximumFractionDigits: d });

const entrada =
  "bg-concrete-800 border border-concrete-700 rounded px-2 py-1 text-sm text-concrete-100 outline-none focus:border-brand-600 w-full";

// Un campo vacío queda como NaN (vacío en pantalla) y se rechaza al priorizar: nunca se envía como 0, que en
// «riesgo después» significaría una intervención que elimina todo el riesgo.
function Numero({ valor, cambiar, paso = "any" }: { valor: number; cambiar: (v: number) => void; paso?: string }) {
  return (
    <input type="number" step={paso} value={Number.isFinite(valor) ? valor : ""}
      onChange={(e) => cambiar(e.target.value.trim() === "" ? NaN : Number(e.target.value))}
      aria-invalid={!Number.isFinite(valor)}
      className={`${entrada} ${Number.isFinite(valor) ? "" : "border-red-600"}`} />
  );
}

/** Nombres de los campos numéricos vacíos, para decirle al usuario qué falta. */
function camposVacios(grupos: GrupoVivienda[], presupuesto: number, equidad: number): string[] {
  const faltan: string[] = [];
  const revisar = (v: number | undefined, nombre: string) => { if (v === undefined || !Number.isFinite(v)) faltan.push(nombre); };
  grupos.forEach((g) => {
    const n = g.id || "grupo sin nombre";
    revisar(g.viviendas, `${n}: viviendas`);
    revisar(g.ocupantes_por_vivienda, `${n}: ocupantes por vivienda`);
    revisar(g.riesgo_base, `${n}: riesgo base`);
    g.opciones.forEach((o) => {
      revisar(o.costo_por_vivienda, `${n} / ${o.nombre}: costo por vivienda`);
      revisar(o.riesgo_residual, `${n} / ${o.nombre}: riesgo después`);
    });
    (g.obras_grupo ?? []).forEach((ob) => {
      revisar(ob.costo_total, `${n} / ${ob.nombre}: costo total`);
      revisar(ob.factor_riesgo, `${n} / ${ob.nombre}: fracción de riesgo que queda`);
    });
  });
  revisar(presupuesto, "presupuesto");
  revisar(equidad, "reducción mínima por zona");
  return faltan;
}

export default function PriorizacionPanel() {
  const [grupos, setGrupos] = useState<GrupoVivienda[]>(GRUPOS_EJEMPLO);
  const [presupuesto, setPresupuesto] = useState(600_000_000);
  const [equidad, setEquidad] = useState(0);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<PriorizacionRespuesta | null>(null);
  const [desactualizado, setDesactualizado] = useState(false);
  const peticion = useRef(0);

  // Cualquier cambio después de priorizar marca el resultado como del cálculo anterior.
  const marcar = <T,>(f: (v: T) => void) => (v: T) => { f(v); if (res) setDesactualizado(true); };

  const cambiarGrupo = (i: number, cambio: Partial<GrupoVivienda>) => {
    setGrupos((gs) => gs.map((g, k) => (k === i ? { ...g, ...cambio } : g)));
    if (res) setDesactualizado(true);
  };
  const cambiarOpcion = (i: number, j: number, cambio: Partial<OpcionIntervencion>) =>
    cambiarGrupo(i, { opciones: grupos[i].opciones.map((o, k) => (k === j ? { ...o, ...cambio } : o)) });
  const obrasDe = (g: GrupoVivienda): ObraGrupo[] => g.obras_grupo ?? [];
  const cambiarObra = (i: number, j: number, cambio: Partial<ObraGrupo>) =>
    cambiarGrupo(i, { obras_grupo: obrasDe(grupos[i]).map((o, k) => (k === j ? { ...o, ...cambio } : o)) });

  async function calcular() {
    const faltan = camposVacios(grupos, presupuesto, equidad);
    if (faltan.length > 0) {
      setError(`Completa estos datos: ${faltan.join("; ")}.`);
      return;
    }
    const id = ++peticion.current;
    setCargando(true);
    setError(null);
    try {
      const r = await priorizarVivienda({ grupos, presupuesto, reduccion_minima_por_zona: equidad, puntos_curva: 6 });
      if (id !== peticion.current) return;
      setRes(r);
      setDesactualizado(false);
    } catch (e) {
      if (id !== peticion.current) return;
      setRes(null);
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      if (id === peticion.current) setCargando(false);
    }
  }

  const maxCurva = Math.max(1e-9, ...(res?.curva_presupuesto.map((p) => p.riesgo_reducido ?? 0) ?? [0]));

  return (
    <div className="max-w-5xl mx-auto p-4 space-y-5 text-concrete-100">
      <header className="space-y-1">
        <h1 className="text-xl font-semibold">Priorización del mejoramiento de vivienda</h1>
        <p className="text-sm text-concrete-400">
          Con un presupuesto que no alcanza para todas, ¿qué viviendas intervenir primero y con qué intervención? El índice
          de riesgo por vivienda (0 a 1) lo define usted; el motor no lo calcula, lo optimiza. Además de intervenciones por vivienda, puede declarar obras que cubren todo el grupo (por ejemplo,
          estabilización de una ladera). Use datos agregados por
          barrio o manzana, sin nombres ni direcciones.
        </p>
      </header>

      <section className="space-y-3">
        {grupos.map((g, i) => (
          <div key={i} className="rounded-lg border border-concrete-800 p-3 space-y-2">
            <div className="grid grid-cols-2 sm:grid-cols-6 gap-2 items-end">
              <label className="text-xs text-concrete-400 col-span-2 sm:col-span-1">Grupo<input value={g.id} onChange={(e) => cambiarGrupo(i, { id: e.target.value })} className={entrada} /></label>
              <label className="text-xs text-concrete-400">Zona<input value={g.zona} onChange={(e) => cambiarGrupo(i, { zona: e.target.value })} className={entrada} /></label>
              <label className="text-xs text-concrete-400">Viviendas<Numero valor={g.viviendas} paso="1" cambiar={(v) => cambiarGrupo(i, { viviendas: v })} /></label>
              <label className="text-xs text-concrete-400">Ocupantes/vivienda<Numero valor={g.ocupantes_por_vivienda} cambiar={(v) => cambiarGrupo(i, { ocupantes_por_vivienda: v })} /></label>
              <label className="text-xs text-concrete-400">Riesgo base (0–1)<Numero valor={g.riesgo_base} cambiar={(v) => cambiarGrupo(i, { riesgo_base: v })} /></label>
              <button onClick={() => { setGrupos((gs) => gs.filter((_, k) => k !== i)); if (res) setDesactualizado(true); }} disabled={grupos.length === 1}
                className="text-concrete-500 hover:text-red-800 disabled:opacity-30 justify-self-end" aria-label="Quitar grupo"><Trash2 size={16} /></button>
            </div>
            {g.opciones.map((o, j) => (
              <div key={j} className="grid grid-cols-2 sm:grid-cols-6 gap-2 items-end pl-3 border-l border-concrete-700">
                <label className="text-xs text-concrete-400 col-span-2">Intervención<input value={o.nombre} onChange={(e) => cambiarOpcion(i, j, { nombre: e.target.value })} className={entrada} /></label>
                <label className="text-xs text-concrete-400 col-span-2 sm:col-span-1">Costo por vivienda (COP)<Numero valor={o.costo_por_vivienda} cambiar={(v) => cambiarOpcion(i, j, { costo_por_vivienda: v })} /></label>
                <label className="text-xs text-concrete-400">Riesgo después<Numero valor={o.riesgo_residual} cambiar={(v) => cambiarOpcion(i, j, { riesgo_residual: v })} /></label>
                <label className="text-xs text-concrete-400 flex items-center gap-1 col-span-2 sm:col-span-1">
                  <input type="checkbox" checked={o.tipo === "demoler_reconstruir"}
                    onChange={(e) => cambiarOpcion(i, j, e.target.checked ? { tipo: "demoler_reconstruir" } : { tipo: "intervencion", costo_escombro_por_vivienda: undefined })} />
                  Demoler y reconstruir
                </label>
                {o.tipo === "demoler_reconstruir" && (
                  <label className="text-xs text-concrete-400 col-span-2 sm:col-span-1">Costo del escombro por vivienda (COP)
                    <input type="number" step="any" value={o.costo_escombro_por_vivienda ?? ""} placeholder="sin declarar"
                      onChange={(e) => cambiarOpcion(i, j, { costo_escombro_por_vivienda: e.target.value === "" ? undefined : Number(e.target.value) })}
                      className={entrada} />
                  </label>
                )}
                <button onClick={() => cambiarGrupo(i, { opciones: g.opciones.filter((_, k) => k !== j) })} disabled={g.opciones.length === 1}
                  className="text-concrete-500 hover:text-red-800 disabled:opacity-30 justify-self-end" aria-label="Quitar intervención"><Trash2 size={14} /></button>
              </div>
            ))}
            {obrasDe(g).map((ob, j) => (
              <div key={`obra-${j}`} className="grid grid-cols-2 sm:grid-cols-6 gap-2 items-end pl-3 border-l border-amber-300">
                <label className="text-xs text-concrete-400 col-span-2">Obra de todo el grupo<input value={ob.nombre} onChange={(e) => cambiarObra(i, j, { nombre: e.target.value })} className={entrada} /></label>
                <label className="text-xs text-concrete-400 col-span-2 sm:col-span-1">Costo total (COP)<Numero valor={ob.costo_total} cambiar={(v) => cambiarObra(i, j, { costo_total: v })} /></label>
                <label className="text-xs text-concrete-400">Fracción de riesgo que queda<Numero valor={ob.factor_riesgo} cambiar={(v) => cambiarObra(i, j, { factor_riesgo: v })} /></label>
                <button onClick={() => cambiarGrupo(i, { obras_grupo: obrasDe(g).filter((_, k) => k !== j) })}
                  className="text-concrete-500 hover:text-red-800 justify-self-end" aria-label="Quitar obra"><Trash2 size={14} /></button>
              </div>
            ))}
            <div className="flex gap-4">
              <button onClick={() => cambiarGrupo(i, { opciones: [...g.opciones, { nombre: `opción ${g.opciones.length + 1}`, costo_por_vivienda: 10_000_000, riesgo_residual: NaN }] })}
                className="text-xs text-brand-400 flex items-center gap-1"><Plus size={12} /> intervención</button>
              <button onClick={() => cambiarGrupo(i, { obras_grupo: [...obrasDe(g), { nombre: `obra ${obrasDe(g).length + 1}`, costo_total: 500_000_000, factor_riesgo: 0.5 }] })}
                disabled={obrasDe(g).length >= 5}
                className="text-xs text-amber-800 flex items-center gap-1 disabled:opacity-30"><Plus size={12} /> obra de todo el grupo</button>
            </div>
          </div>
        ))}
        <button onClick={() => { if (res) setDesactualizado(true); setGrupos((gs) => [...gs, { id: `grupo-${gs.length + 1}`, zona: "Barrio", viviendas: 10, ocupantes_por_vivienda: 4, riesgo_base: 0.5, opciones: [{ nombre: "reforzamiento", costo_por_vivienda: 10_000_000, riesgo_residual: NaN }] }]); }}
          className="text-sm text-brand-400 flex items-center gap-1"><Plus size={14} /> grupo de viviendas</button>
      </section>

      <section className="grid sm:grid-cols-3 gap-3 items-end">
        <label className="text-xs text-concrete-400">Presupuesto (COP)<Numero valor={presupuesto} cambiar={marcar(setPresupuesto)} /></label>
        <label className="text-xs text-concrete-400">Reducción mínima por zona (0–1, equidad)<Numero valor={equidad} cambiar={marcar(setEquidad)} /></label>
        <button onClick={calcular} disabled={cargando}
          className="bg-brand-600 hover:bg-brand-500 text-white disabled:opacity-50 rounded-lg px-4 py-2 text-sm font-medium flex items-center justify-center gap-2">
          {cargando && <Loader2 size={14} className="animate-spin" />} Priorizar
        </button>
      </section>

      {error && <p className="text-sm text-red-800 border border-red-300 rounded-lg p-3">{error}</p>}

      {res && (
        <section className="space-y-4">
          {desactualizado && (
            <p role="status" className="text-xs text-amber-800 border border-amber-300 rounded-lg p-2">
              Cambiaste datos después de priorizar: esta asignación es del cálculo anterior. Vuelve a priorizar para ver la nueva.
            </p>
          )}
          <p className="text-sm">
            Con {cop(res.costo_total)} se reduce el {num((res.riesgo_reducido_total / res.riesgo_base_total) * 100, 1)} % del riesgo total
            ({num(res.riesgo_reducido_total)} de {num(res.riesgo_base_total)} ocupantes-riesgo). Sin usar: {cop(res.presupuesto_sin_usar)}.
            {!res.optimo_exacto && ` Óptimo no demostrado: brecha ≤ ${num(res.brecha_optimalidad * 100, 3)} %.`}
          </p>

          <table className="w-full text-sm">
            <thead className="text-xs text-concrete-400 text-left">
              <tr><th>#</th><th>Grupo</th><th>Zona</th><th>Intervención</th><th className="text-right">Viviendas</th><th className="text-right">Costo</th><th className="text-right">Riesgo reducido por millón</th></tr>
            </thead>
            <tbody>
              {res.asignaciones.map((a, k) => (
                <tr key={k} className="border-t border-concrete-800">
                  <td>{k + 1}</td><td>{a.grupo}</td><td>{a.zona}</td><td>{a.opcion}{a.tipo === "grupo" && <span className="ml-1 text-amber-800">(obra de todo el grupo)</span>}</td>
                  <td className="text-right">{a.viviendas}</td><td className="text-right">{cop(a.costo)}</td><td className="text-right">{num(a.eficiencia, 4)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div>
            <h2 className="text-sm font-medium mb-2">Presupuesto contra riesgo reducido</h2>
            <div className="space-y-1">
              {res.curva_presupuesto.map((p, k) => (
                <div key={k} className="flex items-center gap-2 text-xs">
                  <span className="w-40 text-concrete-400">{cop(p.presupuesto)}</span>
                  {p.factible ? (
                    <div className="flex-1 bg-concrete-800 rounded h-3"><div className="bg-brand-500 h-3 rounded" style={{ width: `${((p.riesgo_reducido ?? 0) / maxCurva) * 100}%` }} /></div>
                  ) : <span className="text-concrete-500">{p.estado === "no_determinado" ? "no se encontró solución a tiempo; puede existir" : "no cumple la equidad con este presupuesto"}</span>}
                  <span className="w-20 text-right">{p.riesgo_reducido !== null ? num(p.riesgo_reducido) : "—"}</span>
                  {p.exacta === false && <span className="text-amber-800">aproximado, hasta {num((p.brecha ?? 0) * 100, 1)} % por debajo</span>}
                </div>
              ))}
            </div>
          </div>

          <div>
            <h2 className="text-sm font-medium mb-1">Sensibilidad</h2>
            <ul className="text-xs text-concrete-300 space-y-1">
              {Object.values(res.sensibilidad).map((e, k) => (
                <li key={k}>
                  Si {e.descripcion}: {e.factible
                    ? `se reduce ${num(e.riesgo_reducido ?? 0)} y el ${num((e.coincidencia_asignacion ?? 0) * 100, 0)} % de las viviendas intervenidas conserva la misma decisión.`
                    : e.estado === "no_determinado" ? "no se encontró solución a tiempo; puede existir." : "no hay solución que cumpla la equidad."}
                </li>
              ))}
            </ul>
          </div>

          <div className="text-xs text-amber-800 border border-amber-300 rounded-lg p-3 space-y-1">
            {(res.resultados.asignacion?.advertencias ?? [res.aviso_priorizacion]).map((a, k) => (
              <p key={k} className="flex gap-2"><AlertTriangle size={12} className="mt-0.5 shrink-0" />{a}</p>
            ))}
            <p className="text-concrete-400">{res.aviso_responsabilidad}</p>
          </div>
        </section>
      )}
    </div>
  );
}
