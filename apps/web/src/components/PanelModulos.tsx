"use client";

import { useMemo, useRef, useState, type ReactNode } from "react";
import { Loader2, Save, Check, ChevronDown, ChevronUp } from "lucide-react";
import clsx from "clsx";
import ResultView from "@/components/aquai/ResultView";
import { supabase } from "@/lib/supabase";

// Panel común de los dominios con formulario por módulo (AquAI, GeoPot, Vías, Gerencia). Antes eran cuatro copias.

export type TipoCampo = "number" | "text" | "select" | "date" | "pairs";

export interface CampoSpec {
  key: string;
  label: string;
  type: TipoCampo;
  options?: { value: string; label: string }[];
  default?: number | string;
  step?: number;
  required?: boolean; // por defecto true; si es false y queda vacío, se omite del envío
  help?: string;
  /** Si existe y devuelve false, el campo no se muestra ni se exige. */
  visibleSi?: (raw: Record<string, string>) => boolean;
}

export interface ModuloSpec {
  id: string;
  label: string;
  grupo: string;
  descripcion: string;
  normaRef: string;
  fields: CampoSpec[];
  submit: (payload: Record<string, unknown>) => Promise<Record<string, unknown>>;
  transform?: (raw: Record<string, string>) => Record<string, unknown>;
  /** Comprobación propia del módulo antes de enviar; devuelve el mensaje si falta algo. */
  validar?: (raw: Record<string, string>) => string | null;
}

export function campoVisible(campo: CampoSpec, raw: Record<string, string>): boolean {
  return campo.visibleSi ? campo.visibleSi(raw) : true;
}

function defaultsFor(fields: CampoSpec[]): Record<string, string> {
  return fields.reduce<Record<string, string>>((acc, f) => {
    acc[f.key] = f.default !== undefined ? String(f.default) : "";
    return acc;
  }, {});
}

/** Etiquetas de los campos numéricos obligatorios vacíos o no numéricos. Un vacío nunca se envía como 0. */
export function camposFaltantes(mod: ModuloSpec, raw: Record<string, string>): string[] {
  return mod.fields
    .filter((f) => f.type === "number" && f.required !== false && campoVisible(f, raw))
    .filter((f) => {
      const v = (raw[f.key] ?? "").trim();
      return v === "" || !Number.isFinite(Number(v));
    })
    .map((f) => f.label);
}

export function construirEnvio(mod: ModuloSpec, raw: Record<string, string>): Record<string, unknown> {
  const faltan = camposFaltantes(mod, raw);
  if (faltan.length > 0) throw new Error(`Completa estos datos: ${faltan.join("; ")}.`);
  const propio = mod.validar?.(raw);
  if (propio) throw new Error(propio);

  const visibles: Record<string, string> = {};
  for (const f of mod.fields) if (campoVisible(f, raw)) visibles[f.key] = raw[f.key] ?? "";
  const base = mod.transform ? mod.transform(visibles) : visibles;
  const payload: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(base)) {
    const field = mod.fields.find((f) => f.key === key);
    if (typeof value !== "string") {
      payload[key] = value; // ya transformado por el módulo
      continue;
    }
    if (value.trim() === "") {
      // Opcional vacío: el backend usa su propio valor por defecto. Un texto obligatorio vacío se envía como antes.
      if (field?.required !== false && field?.type !== "number") payload[key] = value;
      continue;
    }
    payload[key] = field?.type === "number" ? Number(value) : value;
  }
  return payload;
}

const ENTRADA =
  "bg-concrete-800 border border-concrete-700 rounded-lg px-2 py-1.5 text-sm text-concrete-100 outline-none focus:border-brand-600";

function Campo({ field, value, onChange }: { field: CampoSpec; value: string; onChange: (v: string) => void }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-xs text-concrete-400">
        {field.label}
        {field.required === false && <span className="text-concrete-500"> (opcional)</span>}
      </span>
      {field.type === "select" ? (
        <select value={value} onChange={(e) => onChange(e.target.value)} className={ENTRADA}>
          {field.required === false && <option value="">—</option>}
          {field.options?.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      ) : field.type === "pairs" ? (
        <textarea value={value} onChange={(e) => onChange(e.target.value)} rows={5} className={clsx(ENTRADA, "text-xs font-mono resize-y")} />
      ) : (
        <input
          type={field.type === "number" ? "number" : field.type === "date" ? "date" : "text"}
          step={field.type === "number" ? (field.step ?? "any") : undefined}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={field.required === false ? "—" : undefined}
          className={clsx(ENTRADA, "tabular-nums")}
        />
      )}
      {field.help && <span className="text-[10px] text-concrete-500">{field.help}</span>}
    </label>
  );
}

interface Resultado {
  moduloId: string;
  entradas: Record<string, unknown>;
  datos: Record<string, unknown>;
}

export default function PanelModulos({
  modulos,
  colores,
  icono,
  titulo,
  etiqueta,
  tabla,
  prefijoNombre,
  limiteVisible,
  columnasExtra,
}: {
  modulos: ModuloSpec[];
  colores: Record<string, string>;
  icono: ReactNode;
  titulo: ReactNode;
  etiqueta: string;
  tabla: string;
  prefijoNombre: string;
  limiteVisible?: number;
  columnasExtra?: (datos: Record<string, unknown>) => Record<string, unknown>;
}) {
  const [activeId, setActiveId] = useState(modulos[0].id);
  const active = useMemo(() => modulos.find((m) => m.id === activeId)!, [modulos, activeId]);

  const [formState, setFormState] = useState<Record<string, Record<string, string>>>(() =>
    modulos.reduce<Record<string, Record<string, string>>>((acc, m) => {
      acc[m.id] = defaultsFor(m.fields);
      return acc;
    }, {})
  );
  // Cada cálculo lleva un número; una respuesta que llega después de otro cálculo o de cambiar de módulo se descarta.
  const peticion = useRef(0);
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [desactualizado, setDesactualizado] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mostrarTodos, setMostrarTodos] = useState(false);

  const [nombreProyecto, setNombreProyecto] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const values = formState[activeId];
  // Un guardado que termina tarde solo marca «Guardado» si su resultado sigue en pantalla.
  const enPantalla = useRef<Resultado | null>(null);
  enPantalla.current = resultado;

  const handleField = (key: string, v: string) => {
    setFormState((prev) => ({ ...prev, [activeId]: { ...prev[activeId], [key]: v } }));
    // También mientras calcula: la respuesta será de los datos que se enviaron, no de los que se ven.
    if (resultado || loading) setDesactualizado(true);
  };

  const handleSelectModule = (id: string) => {
    peticion.current += 1;
    setActiveId(id);
    setResultado(null);
    setDesactualizado(false);
    setLoading(false);
    setError(null);
    setSaved(false);
    setSaveError(null);
  };

  const handleCalcular = async () => {
    const id = ++peticion.current;
    const modulo = active;
    setError(null);
    setResultado(null);
    setDesactualizado(false);
    setSaved(false);
    setSaveError(null);
    let entradas: Record<string, unknown>;
    try {
      entradas = construirEnvio(modulo, values);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Revisa los datos del formulario.");
      return;
    }
    setLoading(true);
    try {
      const datos = await modulo.submit(entradas);
      if (id !== peticion.current) return;
      setResultado({ moduloId: modulo.id, entradas, datos });
    } catch (e: unknown) {
      if (id !== peticion.current) return;
      setError(e instanceof Error ? e.message : "Error calculando el módulo");
    } finally {
      if (id === peticion.current) setLoading(false);
    }
  };

  const handleGuardar = async () => {
    if (!resultado) return;
    const modulo = modulos.find((m) => m.id === resultado.moduloId)!;
    setSaving(true);
    setSaveError(null);
    try {
      const { data: session } = await supabase.auth.getSession();
      const userId = session.session?.user.id;
      if (!userId) throw new Error("Debes iniciar sesión para guardar en Proyectos.");

      // Se guardan las entradas con que se calculó, no lo que tenga el formulario ahora.
      const { error: insertError } = await supabase.from(tabla).insert({
        user_id: userId,
        nombre_proyecto: nombreProyecto || `${prefijoNombre} · ${modulo.label}`,
        entradas: resultado.entradas,
        resultados: resultado.datos,
        notas: { modulo: modulo.id },
        ...(columnasExtra ? columnasExtra(resultado.datos) : {}),
      });
      if (insertError) throw new Error(insertError.message);
      if (enPantalla.current === resultado) setSaved(true);
    } catch (e: unknown) {
      if (enPantalla.current === resultado) setSaveError(e instanceof Error ? e.message : "Error guardando el proyecto");
    } finally {
      setSaving(false);
    }
  };

  const limite = limiteVisible ?? modulos.length;
  const visibles = mostrarTodos ? modulos : modulos.slice(0, limite);
  const resultadoVisible = resultado && resultado.moduloId === activeId && !loading ? resultado : null;

  return (
    <div className="flex flex-col gap-3 h-full overflow-y-auto px-4 py-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-concrete-300 uppercase tracking-wide flex items-center gap-2">
          {icono} {titulo}
        </h2>
        <span className="text-xs text-concrete-500">{etiqueta}</span>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {visibles.map((m) => (
          <button
            key={m.id}
            onClick={() => handleSelectModule(m.id)}
            className={clsx(
              "text-xs px-2.5 py-1 rounded-full border transition",
              activeId === m.id ? colores[m.grupo] : "border-concrete-700 text-concrete-400 hover:border-concrete-500"
            )}
          >
            {m.label}
          </button>
        ))}
        {modulos.length > limite && (
          <button
            onClick={() => setMostrarTodos((v) => !v)}
            className="text-xs px-2.5 py-1 rounded-full border border-concrete-700 text-concrete-500 hover:text-concrete-300 flex items-center gap-1"
          >
            {mostrarTodos ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            {mostrarTodos ? "Ver menos" : "Ver todos"}
          </button>
        )}
      </div>

      <div className={clsx("rounded-xl border px-3 py-2", colores[active.grupo])}>
        <p className="text-xs font-medium">{active.descripcion}</p>
        <p className="text-[10px] mt-1 opacity-80">📐 {active.normaRef}</p>
      </div>

      <div className="grid grid-cols-2 gap-2.5 bg-concrete-900 border border-concrete-700 rounded-xl p-3">
        {active.fields
          .filter((f) => campoVisible(f, values))
          .map((f) => (
            <div key={f.key} className={f.type === "pairs" || (f.type === "select" && f.options && f.options.length > 3) ? "col-span-2" : ""}>
              <Campo field={f} value={values[f.key] ?? ""} onChange={(v) => handleField(f.key, v)} />
            </div>
          ))}
      </div>

      <button
        onClick={handleCalcular}
        disabled={loading}
        className="bg-brand-600 hover:bg-brand-500 disabled:opacity-50 text-ink-950 text-sm font-medium rounded-xl py-2.5 flex items-center justify-center gap-2 transition"
      >
        {loading ? <Loader2 size={16} className="animate-spin" /> : null}
        {loading ? "Calculando…" : "Calcular"}
      </button>

      {error && (
        <div role="alert" className="text-xs text-red-800 bg-red-50 border border-red-300 rounded-xl px-3 py-2">{error}</div>
      )}

      {resultadoVisible && (
        <div className="bg-concrete-900 border border-brand-700/50 rounded-2xl p-4">
          <p className="font-bold text-concrete-50 text-sm mb-3">Resultado — {active.label}</p>
          {desactualizado && (
            <p role="status" className="text-xs text-amber-800 border border-amber-300 bg-amber-50 rounded-lg px-2 py-1.5 mb-3">
              Cambiaste datos después de calcular: este resultado es del cálculo anterior. Recalcula para ver el nuevo.
              Si lo guardas, se guardan los datos con que se calculó.
            </p>
          )}
          <ResultView data={resultadoVisible.datos} />

          <div className="mt-4 border-t border-concrete-800 pt-3 flex flex-col gap-2">
            <div className="flex gap-2">
              <input
                type="text"
                aria-label="Nombre del proyecto"
                value={nombreProyecto}
                onChange={(e) => setNombreProyecto(e.target.value)}
                placeholder={`${prefijoNombre} · ${active.label}`}
                className="flex-1 bg-concrete-800 border border-concrete-700 rounded-lg px-2 py-1.5 text-xs text-concrete-100 outline-none focus:border-brand-600"
              />
              <button
                onClick={handleGuardar}
                disabled={saving}
                className="flex items-center gap-1.5 text-xs bg-concrete-800 hover:bg-concrete-700 disabled:opacity-50 border border-concrete-700 rounded-lg px-3 py-1.5 text-concrete-200 transition"
              >
                {saving ? <Loader2 size={12} className="animate-spin" /> : saved ? <Check size={12} className="text-green-800" /> : <Save size={12} />}
                {saved ? "Guardado" : "Guardar en Proyectos"}
              </button>
            </div>
            {saveError && <p className="text-[10px] text-red-800">{saveError}</p>}
          </div>
        </div>
      )}
    </div>
  );
}
