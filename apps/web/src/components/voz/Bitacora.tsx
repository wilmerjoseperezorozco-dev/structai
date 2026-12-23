"use client";

import { Loader2, Pencil, Plus, Printer, Trash2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FotosNota } from "@/components/voz/FotosNota";
import { InterruptorSonido } from "@/components/voz/InterruptorSonido";
import { Microfono } from "@/components/voz/Microfono";
import { bitacoraHtml, cifras, fechaLarga, hoy, ordenar, porFecha, TIPOS, type Nota, type Renglon, type Tipo } from "@/lib/bitacora";
import { borrarDelDeposito, descartar, enlaces, quitarDelEquipo, subir } from "@/lib/fotos";
import { imprimir } from "@/lib/memoria-html";
import { supabase } from "@/lib/supabase";

const CAMPOS = "id, obra, fecha, tipo, texto, por_voz, fotos, creada_en, editada_en";
const caja = "w-full rounded-lg border border-concrete-700 bg-white px-3 py-2 text-base text-concrete-100 focus:border-navy-500 focus:outline-none focus:ring-1 focus:ring-navy-500 sm:text-sm";
const sutil = "inline-flex min-h-11 items-center gap-2 rounded-lg border border-concrete-700 bg-white px-3 text-sm text-concrete-200 transition hover:border-navy-300 disabled:opacity-60";
const PAGINA = 1000;
const A_LA_VISTA = 200;
const ERROR = "No se pudo conectar con tu bitácora. Lo que escribiste sigue en este equipo.";

const conClave = (r: Renglon): Renglon => ({ ...r, clave: r.clave ?? crypto.randomUUID() });
interface Borrador { obra: string; fecha: string; renglones: Renglon[] }

function EditorRenglon({ r, cambiar }: { r: Renglon; cambiar: (r: Renglon) => void }) {
  const nums = cifras(r.texto);
  return (
    <div className="grid gap-2 sm:grid-cols-[11rem_1fr]">
      <select aria-label="Tipo de nota" value={r.tipo} onChange={(e) => cambiar({ ...r, tipo: e.target.value as Tipo })} className={`${caja} min-h-11 self-start`}>
        {Object.entries(TIPOS).map(([id, t]) => <option key={id} value={id}>{t}</option>)}
      </select>
      <div>
        <textarea aria-label="Texto de la nota" rows={2} maxLength={2000} value={r.texto} onChange={(e) => cambiar({ ...r, texto: e.target.value })} className={caja} />
        {r.por_voz && nums.length > 0 && <p className="mt-1 text-sm text-bronze-300">Confirma las cifras: <b>{nums.join(", ")}</b></p>}
      </div>
    </div>
  );
}

export default function Bitacora() {
  const [clave, setClave] = useState<string | null>(null);
  const [b, setB] = useState<Borrador>({ obra: "", fecha: hoy(), renglones: [] });
  const [notas, setNotas] = useState<Nota[] | null>(null);
  const [filtro, setFiltro] = useState("");
  const [tope, setTope] = useState(A_LA_VISTA);
  const [error, setError] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [editando, setEditando] = useState<Nota | null>(null);
  const [preparando, setPreparando] = useState(0); // fotos que se están reduciendo
  const [urls, setUrls] = useState<Record<string, string>>({});
  const pedidas = useRef(new Set<string>());
  const [borrar, setBorrar] = useState<string | null>(null);

  const cargar = useCallback(async () => {
    // Supabase entrega hasta 1000 filas por consulta: se piden todas, para que la impresión no salga incompleta.
    const todas: Nota[] = [];
    let e: unknown = null;
    for (let desde = 0; ; desde += PAGINA) {
      const r = await supabase.from("bitacora_notas").select(CAMPOS).order("fecha", { ascending: false }).order("creada_en").order("id").range(desde, desde + PAGINA - 1);
      e = r.error;
      if (e) break;
      todas.push(...(r.data as Nota[]));
      if (r.data!.length < PAGINA) break;
    }
    if (e) { setError("No se pudo abrir tu bitácora. Puedes seguir dictando: lo que escribas queda en este equipo."); return; }
    setNotas(todas);
    setError(null);
  }, []);

  // El borrador vive en el equipo, por cuenta: en obra la señal se va y no se puede perder lo dictado.
  useEffect(() => {
    void supabase.auth.getSession().then(({ data }) => {
      const k = `structai_bitacora_borrador_${data.session?.user.id ?? "anonimo"}`;
      try {
        const g = JSON.parse(localStorage.getItem(k) ?? "null") as Borrador | null;
        if (g && Array.isArray(g.renglones)) setB({ ...g, fecha: g.renglones.length ? g.fecha : hoy(), renglones: g.renglones.map(conClave) });
      } catch { /* borrador dañado: se empieza de cero */ }
      setClave(k);
    });
    void cargar();
  }, [cargar]);
  useEffect(() => {
    if (clave) try { localStorage.setItem(clave, JSON.stringify(b)); } catch { /* sin espacio: sigue en memoria */ }
  }, [clave, b]);

  const obras = useMemo(() => Array.from(new Set((notas ?? []).map((n) => n.obra))).sort(), [notas]);
  // Una foto tarda en reducirse: mientras tanto el renglón puede cambiar de lugar, así que se busca por su clave.
  const ponerFotos = (r: Renglon, cambio: (f: string[]) => string[]) =>
    setB((x) => ({ ...x, renglones: x.renglones.map((y) => (y.clave === r.clave ? { ...y, fotos: cambio(y.fotos ?? []) } : y)) }));
  const visibles = (notas ?? []).filter((n) => !filtro || n.obra === filtro);
  const obraImpresa = filtro || (obras.length === 1 ? obras[0] : "");
  const agregar = (rs: Renglon[]) => { setAviso(null); setB((x) => ({ ...x, renglones: [...x.renglones, ...rs.map(conClave)] })); };
  const listos = b.renglones.filter((r) => r.texto.trim());

  // Los enlaces de las fotos a la vista se piden una sola vez.
  const mostradas = visibles.slice(0, tope);
  const porPedir = mostradas.flatMap((n) => n.fotos ?? []).filter((f) => !pedidas.current.has(f)).join();
  useEffect(() => {
    if (!porPedir) return;
    const ids = porPedir.split(",");
    ids.forEach((f) => pedidas.current.add(f));
    enlaces(ids).then((u) => setUrls((x) => ({ ...x, ...u }))).catch(() => ids.forEach((f) => pedidas.current.delete(f)));
  }, [porPedir]);
  const imprimirBitacora = async () => {
    setError(null);
    try { imprimir(bitacoraHtml(obraImpresa, visibles, await enlaces(visibles.flatMap((n) => n.fotos ?? [])))); }
    catch { setError("No se pudieron traer las fotos para imprimir. Inténtalo otra vez."); }
  };

  const guardar = async () => {
    setGuardando(true); setError(null);
    const fotos = listos.flatMap((r) => r.fotos ?? []);
    // Primero las fotos: una nota nunca queda apuntando a una que no subió.
    try { await subir(fotos); } catch (e) {
      setError((e as Error).message);
      setGuardando(false);
      return;
    }
    const { error: e } = await supabase.from("bitacora_notas").insert(listos.map(({ tipo, texto, por_voz, fotos: f = [] }) => ({
      tipo, texto: texto.trim(), por_voz, ...(f.length ? { fotos: f } : {}), obra: b.obra.trim(), fecha: b.fecha })));
    if (e) setError(/5000/.test(e.message) ? e.message : ERROR);
    else {
      // Solo salen los enviados: lo que se dictó mientras guardaba se queda.
      setB((x) => ({ ...x, renglones: x.renglones.filter((r) => !listos.includes(r) && (r.texto.trim() || r.fotos?.length)) }));
      void quitarDelEquipo(fotos);
      setAviso(listos.length === 1 ? "Nota guardada." : `${listos.length} notas guardadas.`);
      await cargar();
    }
    setGuardando(false);
  };
  const guardarEdicion = async () => {
    if (!editando) return;
    const { error: e } = await supabase.from("bitacora_notas").update({ tipo: editando.tipo, texto: editando.texto.trim() }).eq("id", editando.id);
    if (e) { setError("No se pudo guardar el cambio. Inténtalo otra vez."); return; }
    setEditando(null);
    await cargar();
  };
  const eliminar = async ({ id, fotos = [] }: Nota) => {
    try { await borrarDelDeposito(fotos); } catch { setError("No se pudieron borrar las fotos de la nota. Inténtalo otra vez."); return; }
    const { error: e } = await supabase.from("bitacora_notas").delete().eq("id", id);
    if (e) { setError("No se pudo borrar la nota. Inténtalo otra vez."); return; }
    setBorrar(null);
    await cargar();
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <h1 className="font-display text-3xl font-semibold text-navy-900">Bitácora de obra</h1>
      <p className="mt-2 max-w-2xl text-concrete-300">Cuenta lo que pasó hoy. StructAI lo escribe, lo separa por tipo y tú lo corriges antes de guardar.</p>

      <section aria-label="Nota nueva" className="mt-6">
        <div className="grid gap-3 sm:grid-cols-[1fr_12rem]">
          <label className="text-sm text-concrete-300">Obra
            <input list="obras" maxLength={120} value={b.obra} onChange={(e) => setB({ ...b, obra: e.target.value })} placeholder="Edificio Torre del Río" className={`${caja} mt-1 min-h-11`} />
          </label>
          <datalist id="obras">{obras.map((o) => <option key={o} value={o} />)}</datalist>
          <label className="text-sm text-concrete-300">Fecha
            <input type="date" value={b.fecha} max={hoy()} onChange={(e) => setB({ ...b, fecha: e.target.value })} className={`${caja} mt-1 min-h-11`} />
          </label>
        </div>
        <div className="mt-4 flex flex-wrap items-start gap-3">
          <Microfono grande alTexto={(t) => agregar(ordenar(t))} desactivado={guardando} />
          <button type="button" className={`${sutil} min-h-14`} disabled={guardando} onClick={() => agregar([{ tipo: "actividad", texto: "", por_voz: false }])}><Plus size={16} aria-hidden /> Escribir a mano</button>
        </div>
        <InterruptorSonido />

        {b.renglones.length > 0 && (
          <fieldset disabled={guardando} className="mt-3 space-y-4 border-y border-concrete-700 py-5">
            {b.renglones.map((r, i) => (
              <div key={r.clave ?? i} className="flex items-start gap-2">
                <div className="min-w-0 flex-1"><EditorRenglon r={r} cambiar={(n) => setB((x) => ({ ...x, renglones: x.renglones.map((y, j) => (j === i ? n : y)) }))} />
                  <div className="sm:pl-[11.5rem]">
                    <FotosNota fotos={r.fotos ?? []} agregar={(id) => ponerFotos(r, (f) => [...f, id])} quitar={(id) => ponerFotos(r, (f) => f.filter((y) => y !== id))}
                      alPreparar={(si) => setPreparando((k) => k + (si ? 1 : -1))} />
                    {!!r.fotos?.length && !r.texto.trim() && <p className="text-sm text-concrete-300">Escribe o dicta qué muestra la foto para poder guardarla.</p>}
                  </div>
                </div>
                <button type="button" aria-label="Quitar renglón" onClick={() => { void descartar(r.fotos ?? []); setB((x) => ({ ...x, renglones: x.renglones.filter((_, j) => j !== i) })); }}
                  className="grid h-11 w-11 shrink-0 place-items-center rounded-lg text-concrete-400 hover:bg-concrete-800 hover:text-red-800"><Trash2 size={16} aria-hidden /></button>
              </div>
            ))}
            <div className="flex flex-wrap items-center gap-3">
              <button type="button" onClick={() => void guardar()} disabled={guardando || preparando > 0 || !listos.length || !b.obra.trim() || !b.fecha}
                className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-bronze-500 px-5 text-sm font-semibold text-white hover:bg-bronze-600 disabled:opacity-60">
                {guardando && <Loader2 size={16} className="animate-spin" aria-hidden />} Guardar en la bitácora
              </button>
              {!b.obra.trim() && <span className="text-sm text-concrete-300">Escribe el nombre de la obra para guardar.</span>}
            </div>
          </fieldset>
        )}
        {error && <p role="alert" className="mt-3 rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
        {aviso && <p role="status" className="mt-3 text-sm text-green-800">{aviso}</p>}
      </section>

      <section aria-label="Notas guardadas" className="mt-10">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="font-display text-xl font-semibold text-navy-900">Notas guardadas</h2>
          <div className="flex flex-wrap gap-2">
            {obras.length > 1 && (
              <select aria-label="Ver obra" value={filtro} onChange={(e) => setFiltro(e.target.value)} className={sutil}>
                <option value="">Todas las obras</option>{obras.map((o) => <option key={o}>{o}</option>)}
              </select>
            )}
            <button type="button" className={sutil} disabled={!obraImpresa || !visibles.length} onClick={() => void imprimirBitacora()}><Printer size={16} aria-hidden /> Imprimir</button>
          </div>
        </div>
        {obras.length > 1 && !filtro && <p className="mt-2 text-sm text-concrete-300">Elige una obra para imprimir su bitácora.</p>}
        {!notas && !error && <p className="mt-4 text-sm text-concrete-300">Abriendo tu bitácora…</p>}
        {notas && !visibles.length && <p className="mt-4 text-sm text-concrete-300">Todavía no hay notas. Dicta la primera, por ejemplo: «Vaciamos las columnas del eje B. Llovió a las tres de la tarde».</p>}
        {porFecha(mostradas).map(([f, ns]) => (
          <div key={f} className="mt-6">
            <h3 className="font-semibold text-navy-900 first-letter:uppercase">{fechaLarga(f)}</h3>
            <ul className="mt-2 divide-y divide-concrete-700 border-t border-concrete-700">
              {ns.map((n) => (
                <li key={n.id} className="py-3">
                  {editando?.id === n.id ? (
                    <>
                      <EditorRenglon r={editando} cambiar={(r) => setEditando({ ...editando, ...r })} />
                      <div className="mt-2 flex gap-2">
                        <button type="button" className={sutil} disabled={!editando.texto.trim()} onClick={() => void guardarEdicion()}>Guardar cambio</button>
                        <button type="button" className={sutil} onClick={() => setEditando(null)}>Cancelar</button>
                      </div>
                    </>
                  ) : (
                    <div className="flex items-start gap-3">
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-concrete-300">{TIPOS[n.tipo]}{!filtro && obras.length > 1 ? `, ${n.obra}` : ""}{n.editada_en ? " (editada)" : ""}</p>
                        <p className="whitespace-pre-wrap break-words text-concrete-100">{n.texto}</p>
                        {!!n.fotos?.length && (
                          <ul className="mt-2 flex flex-wrap gap-2">
                            {n.fotos.map((f, i) => (
                              <li key={f} className="h-24 w-24 overflow-hidden rounded-lg border border-concrete-700 bg-concrete-800">
                                {urls[f] && (
                                  <a href={urls[f]} target="_blank" rel="noopener noreferrer" aria-label={`Abrir la foto ${i + 1}`}>
                                    {/* eslint-disable-next-line @next/next/no-img-element -- enlace privado que vence */}
                                    <img src={urls[f]} width={96} height={96} loading="lazy" alt={`Foto ${i + 1}: ${n.texto.slice(0, 80)}`} className="h-full w-full object-cover" />
                                  </a>
                                )}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                      {borrar === n.id ? (
                        <div className="flex gap-2">
                          <button type="button" autoFocus className={`${sutil} text-red-800`} onClick={() => void eliminar(n)}>Borrar</button>
                          <button type="button" className={sutil} onClick={() => setBorrar(null)}>No</button>
                        </div>
                      ) : (
                        <div className="flex">
                          <button type="button" aria-label="Editar nota" onClick={() => setEditando(n)} className="grid h-11 w-11 place-items-center rounded-lg text-concrete-400 hover:bg-concrete-800 hover:text-navy-700"><Pencil size={16} aria-hidden /></button>
                          <button type="button" aria-label="Borrar nota" onClick={() => setBorrar(n.id)} className="grid h-11 w-11 place-items-center rounded-lg text-concrete-400 hover:bg-concrete-800 hover:text-red-800"><Trash2 size={16} aria-hidden /></button>
                        </div>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
        {visibles.length > tope && <button type="button" className={`${sutil} mt-6`} onClick={() => setTope((t) => t + A_LA_VISTA)}>Ver notas más antiguas</button>}
      </section>
    </div>
  );
}
