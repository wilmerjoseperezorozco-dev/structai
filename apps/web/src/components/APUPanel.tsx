"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { Calculator, ChevronDown, ChevronUp, Copy, Check, Loader2 } from "lucide-react";
import clsx from "clsx";
import { listAPU, calculateAPU, type APUItem, type APUDesglose, formatCOP } from "@/lib/api";
import { supabase } from "@/lib/supabase";
import { formatearFechaColombia } from "@/lib/fecha";

// ── Tarjeta catálogo ──────────────────────────────────────────────────────────

function CatalogCard({
  item,
  onSelect,
}: {
  item: APUItem;
  onSelect: (id: string) => void;
}) {
  const incColor =
    item.incertidumbre_pct < 5
      ? "text-green-800"
      : item.incertidumbre_pct < 10
      ? "text-yellow-800"
      : "text-orange-800";

  return (
    <button
      onClick={() => onSelect(item.id)}
      className="w-full text-left bg-concrete-800 hover:bg-concrete-700 border border-concrete-700 hover:border-brand-600 rounded-xl p-3 transition group"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1 min-w-0">
          <p className="text-xs font-mono text-brand-300 mb-0.5">{item.id}</p>
          <p className="text-sm font-medium text-concrete-100 leading-snug">
            {item.descripcion}
          </p>
          <p className="text-xs text-concrete-500 mt-1">
            {item.capitulo} · {item.unidad}
          </p>
        </div>
        <div className="text-right flex-shrink-0">
          <p className="text-sm font-bold text-concrete-50 tabular-nums">
            {formatCOP(item.precio_unitario)}
          </p>
          <p className={clsx("text-xs font-medium tabular-nums", incColor)}>
            ±{item.incertidumbre_pct}%
          </p>
        </div>
      </div>
    </button>
  );
}

// ── Desglose completo ─────────────────────────────────────────────────────────

// La API devuelve materiales, mano de obra, equipo, costo directo y AIU YA multiplicados por la cantidad, y el precio
// unitario por unidad. Por eso cada cifra se rotula con lo que es, y se muestra el valor de la partida.
function DesglosePanel({ d, cantidad, onClose }: { d: APUDesglose; cantidad: number; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);

  // «Copiado» solo después de que el portapapeles confirma la escritura.
  const copyUUID = async () => {
    try {
      await navigator.clipboard.writeText(d.uuid_trazabilidad);
      setCopyError(false);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopyError(true);
    }
  };
  const cantidadTxt = cantidad.toLocaleString("es-CO");

  const rows = [
    { label: "Materiales",    value: d.costo_materiales, pct: (d.costo_materiales / d.costo_directo) * 100 },
    { label: "Mano de obra",  value: d.costo_mano_obra,  pct: (d.costo_mano_obra  / d.costo_directo) * 100 },
    { label: "Equipo",        value: d.costo_equipo,     pct: (d.costo_equipo     / d.costo_directo) * 100 },
  ];

  return (
    <div className="bg-concrete-900 border border-brand-700/50 rounded-2xl p-4 mt-3">
      {/* Header */}
      <div className="flex items-start justify-between gap-2 mb-4">
        <div>
          <p className="font-bold text-concrete-50 text-sm leading-snug">{d.descripcion}</p>
          <p className="text-xs text-concrete-400 mt-0.5">
            {d.actividad_id} · {d.unidad} · {d.capitulo}
          </p>
          {d.norma_ref && (
            <p className="text-xs font-mono text-brand-400 mt-0.5">📐 {d.norma_ref}</p>
          )}
        </div>
        <button
          onClick={onClose}
          className="text-xs text-concrete-500 hover:text-concrete-300 whitespace-nowrap"
        >
          Cerrar
        </button>
      </div>

      {/* Barra visual de composición */}
      <div className="h-2 rounded-full overflow-hidden flex gap-0.5 mb-3">
        <div className="bg-blue-500  rounded-full" style={{ width: `${rows[0].pct}%` }} />
        <div className="bg-green-500 rounded-full" style={{ width: `${rows[1].pct}%` }} />
        <div className="bg-orange-500 rounded-full" style={{ width: `${rows[2].pct}%` }} />
      </div>
      <div className="flex gap-3 text-[10px] text-concrete-400 mb-4">
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-blue-500 inline-block" /> Mat.</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-green-500 inline-block" /> MO</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-orange-500 inline-block" /> Equipo</span>
      </div>

      {/* Tabla desglose */}
      <p className="text-xs text-concrete-500 mb-1.5">
        Costos para {cantidadTxt} {d.unidad}
      </p>
      <div className="space-y-1.5 text-sm">
        {rows.map((r) => (
          <div key={r.label} className="flex justify-between items-center">
            <span className="text-concrete-400">{r.label}</span>
            <div className="flex items-center gap-3">
              <span className="text-concrete-500 text-xs">{r.pct.toFixed(1)}%</span>
              <span className="text-concrete-200 tabular-nums font-mono text-xs">
                {formatCOP(r.value)}
              </span>
            </div>
          </div>
        ))}

        <div className="border-t border-concrete-700 pt-1.5 flex justify-between items-center">
          <span className="text-concrete-400">Costo Directo</span>
          <span className="text-concrete-200 tabular-nums font-mono text-xs">
            {formatCOP(d.costo_directo)}
          </span>
        </div>

        <div className="flex justify-between items-center">
          <span className="text-concrete-400">AIU (Admin+Impr+Util)</span>
          <span className="text-concrete-200 tabular-nums font-mono text-xs">
            {formatCOP(d.aiu)}
          </span>
        </div>

        <div className="border-t border-brand-700/50 pt-2 flex justify-between items-center">
          <span className="font-bold text-concrete-50">Valor de la partida ({cantidadTxt} {d.unidad})</span>
          <span className="font-bold text-concrete-50 tabular-nums">
            {formatCOP(d.costo_directo + d.aiu)}
          </span>
        </div>

        <div className="flex justify-between items-center">
          <span className="font-bold text-concrete-50">Precio unitario (por {d.unidad})</span>
          <span className="font-bold text-brand-300 text-base tabular-nums">
            {formatCOP(d.precio_unitario)}
          </span>
        </div>
      </div>

      {/* Banda P5–P95 de la distribución simulada (no es un intervalo de confianza, #751) */}
      <div className="mt-3 bg-concrete-800/60 rounded-xl px-3 py-2 text-xs">
        <p className="text-concrete-400 font-medium mb-1">
          Precio unitario: percentiles 5 y 95 de la simulación Monte Carlo (N = 5000)
        </p>
        <div className="flex justify-between text-concrete-300 tabular-nums font-mono">
          <span>P5: {formatCOP(d.pu_p05)}</span>
          <span>P95: {formatCOP(d.pu_p95)}</span>
          <span>σ: {formatCOP(d.pu_std)}</span>
        </div>
      </div>

      {/* Trazabilidad UUID */}
      <div className="mt-3 bg-concrete-800/40 rounded-xl px-3 py-2">
        <div className="flex items-center justify-between">
          <p className="text-[10px] text-concrete-500 font-medium uppercase tracking-wide">
            Trazabilidad
          </p>
          <button
            onClick={copyUUID}
            className="flex items-center gap-1 text-[10px] text-concrete-400 hover:text-brand-300 transition"
          >
            {copied ? <Check size={10} className="text-green-800" /> : <Copy size={10} />}
            {copied ? "Copiado" : copyError ? "No se pudo copiar" : "Copiar"}
          </button>
        </div>
        <p className="text-[10px] font-mono text-concrete-400 break-all mt-0.5">
          {d.uuid_trazabilidad}
        </p>
        <p className="text-[10px] font-mono tabular-nums text-concrete-500 mt-0.5">
          {formatearFechaColombia(d.timestamp)}
        </p>
      </div>
    </div>
  );
}

// ── Panel principal ───────────────────────────────────────────────────────────

export default function APUPanel() {
  const router = useRouter();
  const [items, setItems] = useState<APUItem[]>([]);
  const [loading, setLoading] = useState(true);
  // Dos errores distintos: si falla el catálogo se ofrece reintentar; si falla un cálculo, el catálogo sigue visible y
  // el error aparece bajo la actividad que falló.
  const [errorCatalogo, setErrorCatalogo] = useState<string | null>(null);
  const [errorCalculo, setErrorCalculo] = useState<string | null>(null);
  const [intentoCatalogo, setIntentoCatalogo] = useState(0);
  const [needsAuth, setNeedsAuth] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  // El desglose guarda la actividad y la cantidad con las que se calculó: una respuesta tardía nunca se muestra bajo
  // otra actividad ni con otra cantidad.
  const [desglose, setDesglose] = useState<{ id: string; cantidad: number; d: APUDesglose } | null>(null);
  const [loadingCalc, setLoadingCalc] = useState(false);
  const ultimaSolicitud = useRef(0);
  const [showAll, setShowAll] = useState(false);
  // La cantidad se guarda como texto: un campo vacío o inválido no se convierte en silencio en 0,01.
  const [cantidadTxt, setCantidadTxt] = useState("1");
  const cantidad = Number(cantidadTxt.replace(",", "."));
  const cantidadValida = cantidadTxt.trim() !== "" && Number.isFinite(cantidad) && cantidad > 0;
  // Nombre de proyecto recordado por cuenta en este navegador; el que cuenta es el que viaja a la API.
  const [userId, setUserId] = useState<string | null>(null);
  const [proyectoNombre, setProyectoNombre] = useState("");

  useEffect(() => {
    window.localStorage.removeItem("structai_proyecto_actual");
    supabase.auth
      .getSession()
      .then(({ data }) => {
        const uid = data.session?.user.id ?? null;
        setUserId(uid);
        if (uid) setProyectoNombre(window.localStorage.getItem(`structai_proyecto_actual_${uid}`) ?? "");
      })
      .catch(() => setUserId(null));
  }, []);

  useEffect(() => {
    if (userId) window.localStorage.setItem(`structai_proyecto_actual_${userId}`, proyectoNombre);
  }, [proyectoNombre, userId]);

  useEffect(() => {
    setLoading(true);
    setErrorCatalogo(null);
    listAPU()
      .then(setItems)
      .catch((e) => setErrorCatalogo(e instanceof Error ? e.message : "No se pudo cargar el catálogo"))
      .finally(() => setLoading(false));
  }, [intentoCatalogo]);

  const handleSelect = async (id: string) => {
    if (selected === id) {
      ultimaSolicitud.current++;
      setSelected(null);
      setDesglose(null);
      setErrorCalculo(null);
      setLoadingCalc(false);
      return;
    }
    if (!cantidadValida) {
      setSelected(id);
      setDesglose(null);
      setErrorCalculo("Escribe una cantidad mayor que cero antes de calcular.");
      return;
    }

    // /apu/calculate exige un usuario autenticado (mismo patrón que /ask) —
    // sin este chequeo, el panel dejaba elegir la actividad y mostraba el
    // error crudo del backend ("Falta el header Authorization").
    const { data: { session } } = await supabase.auth.getSession();
    if (!session) {
      setNeedsAuth(true);
      return;
    }

    setNeedsAuth(false);
    setSelected(id);
    setDesglose(null);
    setErrorCalculo(null);
    setLoadingCalc(true);
    const n = ++ultimaSolicitud.current;
    const cant = cantidad;
    try {
      const res = await calculateAPU(id, cant, proyectoNombre.trim() || undefined);
      if (n === ultimaSolicitud.current) setDesglose({ id, cantidad: cant, d: res });
    } catch (e: unknown) {
      if (n === ultimaSolicitud.current) setErrorCalculo(e instanceof Error ? e.message : "No se pudo calcular el APU");
    } finally {
      if (n === ultimaSolicitud.current) setLoadingCalc(false);
    }
  };

  // Agrupar por capítulo
  const byChapter = items.reduce<Record<string, APUItem[]>>((acc, item) => {
    const cap = item.capitulo || "Otros";
    if (!acc[cap]) acc[cap] = [];
    acc[cap].push(item);
    return acc;
  }, {});

  const chapters = Object.keys(byChapter);
  const visibleChapters = showAll ? chapters : chapters.slice(0, 3);

  return (
    <div className="flex flex-col gap-3 h-full overflow-y-auto px-4 py-4">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-concrete-50">
          <Calculator size={18} aria-hidden /> Catálogo de actividades
        </h2>
        <span className="text-xs text-concrete-500">Catálogo de precios StructAI 2026 · Barranquilla</span>
      </div>

      {/* Proyecto (opcional) — agrupa este cálculo en /proyectos */}
      <div className="flex items-center gap-3 bg-concrete-800 border border-concrete-700 focus-within:border-brand-500 rounded-xl px-3 py-2">
        <span className="text-xs text-concrete-400 flex-shrink-0">Proyecto:</span>
        <input
          type="text"
          aria-label="Proyecto"
          placeholder="Sin asignar (opcional)"
          value={proyectoNombre}
          onChange={(e) => setProyectoNombre(e.target.value)}
          className="flex-1 min-w-0 bg-transparent text-sm text-concrete-50 outline-none placeholder:text-concrete-600"
        />
      </div>

      {/* Cantidad multiplicador */}
      <div className="flex items-center gap-3 bg-concrete-800 border border-concrete-700 focus-within:border-brand-500 rounded-xl px-3 py-2">
        <span className="text-xs text-concrete-400">Cantidad:</span>
        <input
          type="text"
          inputMode="decimal"
          aria-label="Cantidad"
          aria-invalid={!cantidadValida}
          value={cantidadTxt}
          onChange={(e) => setCantidadTxt(e.target.value)}
          className={clsx(
            "w-20 bg-transparent text-sm tabular-nums outline-none",
            cantidadValida ? "text-concrete-50" : "text-red-800"
          )}
        />
        <span className="text-xs text-concrete-500 ml-auto">
          (multiplica Mat + MO + Equipo)
        </span>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-10 gap-2 text-brand-400">
          <Loader2 size={18} className="animate-spin" />
          <span className="text-sm">Cargando catálogo…</span>
        </div>
      )}

      {errorCatalogo && (
        <div role="alert" className="flex items-center justify-between gap-3 text-xs text-red-800 bg-red-50 border border-red-300 rounded-xl px-3 py-2">
          <span>No se pudo cargar el catálogo: {errorCatalogo}</span>
          <button
            type="button"
            onClick={() => setIntentoCatalogo((i) => i + 1)}
            className="flex-shrink-0 font-semibold underline underline-offset-2 hover:text-red-950"
          >
            Reintentar
          </button>
        </div>
      )}

      {needsAuth && (
        <div className="flex items-center justify-between gap-3 text-xs text-brand-200 bg-brand-900/30 border border-brand-700 rounded-xl px-3 py-2">
          <span>🔒 Necesitas iniciar sesión para calcular el desglose completo.</span>
          <button
            onClick={() => router.push("/login")}
            className="flex-shrink-0 text-brand-300 hover:text-brand-100 font-semibold underline underline-offset-2"
          >
            Ingresar
          </button>
        </div>
      )}

      {/* Catálogo por capítulos */}
      {!loading && !errorCatalogo && (
        <>
          {items.length === 0 && (
            <p className="rounded-xl border border-concrete-700 px-4 py-8 text-center text-sm text-concrete-400">
              El catálogo llegó sin actividades. Vuelve a cargar la página; si sigue vacío, escríbenos desde Ayuda.
            </p>
          )}
          {visibleChapters.map((cap) => (
            <div key={cap}>
              <p className="text-xs font-semibold text-brand-400 uppercase tracking-wide mb-2">
                {cap}
              </p>
              <div className="space-y-2">
                {byChapter[cap].map((item) => (
                  <div key={item.id}>
                    <CatalogCard item={item} onSelect={handleSelect} />
                    {selected === item.id && (
                      <>
                        {loadingCalc && (
                          <div className="flex items-center gap-2 text-xs text-brand-400 px-2 mt-2">
                            <Loader2 size={12} className="animate-spin" />
                            Calculando con Monte Carlo…
                          </div>
                        )}
                        {errorCalculo && !loadingCalc && (
                          <p role="alert" className="mt-2 text-xs text-red-800 bg-red-50 border border-red-300 rounded-xl px-3 py-2">
                            {errorCalculo}
                          </p>
                        )}
                        {desglose && desglose.id === item.id && !loadingCalc && (
                          <DesglosePanel
                            d={desglose.d}
                            cantidad={desglose.cantidad}
                            onClose={() => { ultimaSolicitud.current++; setSelected(null); setDesglose(null); }}
                          />
                        )}
                      </>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}

          {chapters.length > 3 && (
            <button
              onClick={() => setShowAll((v) => !v)}
              className="flex items-center justify-center gap-2 text-xs text-concrete-400 hover:text-brand-300 border border-concrete-700 hover:border-brand-600 rounded-xl py-2 transition"
            >
              {showAll ? (
                <><ChevronUp size={13} /> Ver menos</>
              ) : (
                <><ChevronDown size={13} /> Ver {chapters.length - 3} capítulos más</>
              )}
            </button>
          )}
        </>
      )}
    </div>
  );
}
