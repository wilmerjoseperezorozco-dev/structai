"use client";

import Link from "next/link";
import { Fragment, useMemo, useRef, useState } from "react";
import { Loader2, Save, Check, ChevronDown, ChevronUp } from "lucide-react";
import clsx from "clsx";
import ResultView from "@/components/aquai/ResultView";
import SupuestosDelMotor from "@/components/SupuestosDelMotor";
import VistaInforme from "@/components/VistaInforme";
import type { Informe } from "@/lib/informe";
import { filasDeSupuestos, notasDeSupuestos } from "@/lib/supuestos";
import { supabase } from "@/lib/supabase";
import { grupoMotor, versionDe } from "@/lib/version-motores";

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
  /** Título bajo el que se agrupa; se escribe una vez, donde empieza el grupo. */
  seccion?: string;
  /** Resultado de otro módulo del mismo panel que puede llenar este campo. */
  desde?: { modulo: string; resultado: string };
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
  /** Datos de muestra que el usuario puede cargar con un botón. */
  ejemplo?: Record<string, string>;
  /** Resultado con dibujo, verificaciones y memoria; sin él se listan los campos tal como llegan. */
  informe?: (datos: Record<string, unknown>, entradas: Record<string, unknown>) => Informe;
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

function datosVisibles(mod: ModuloSpec, raw: Record<string, string>): { etiqueta: string; valor: string }[] {
  return mod.fields
    .filter((f) => campoVisible(f, raw) && (raw[f.key] ?? "").trim() !== "")
    .map((f) => ({ etiqueta: f.label, valor: f.options?.find((o) => o.value === raw[f.key])?.label ?? raw[f.key].replace(".", f.type === "number" ? "," : ".") }));
}

const nombresDe = (mod: ModuloSpec) => Object.fromEntries(mod.fields.map((f) => [f.key, f.label]));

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

const conComa = (x: unknown) => String(x).replace(".", ",");

/** Un resultado que el propio motor marca como no apto se puede ver, pero no se lleva al diseño de otra obra. */
const noApto = (d: Record<string, unknown> | undefined): boolean => d?.apto_para_diseno === false || d?.cumple_dotacion_maxima === false;

function TraerDeOtroModulo({ etiqueta, origen, vencido, disponible, rechazado, onTraer, onFijar }: {
  etiqueta: string; origen?: Origen; vencido: boolean; disponible: unknown; rechazado: boolean; onTraer: () => void; onFijar: () => void;
}) {
  const hay = typeof disponible === "number";
  if (origen && !vencido && !origen.fijado) return <p role="status" className="mt-1 text-xs text-green-800">Traído de «{etiqueta}».</p>;
  return (
    <div className="mt-1 text-xs text-concrete-400">
      {origen?.fijado && <p role="status">{conComa(origen.valor)} quedó fijo: es el valor que tenía «{etiqueta}» antes de cambiar.</p>}
      {vencido && (
        <>
          <p role="alert" className="text-amber-800">«{etiqueta}» cambió después de traer este valor. Recalcúlalo y tráelo otra vez.</p>
          <button type="button" onClick={onFijar} className="min-h-10 text-left text-navy-600 underline underline-offset-2 hover:text-navy-900">
            Seguir con {conComa(origen!.valor)} como dato fijo
          </button>
        </>
      )}
      {hay && rechazado ? (
        <p role="alert" className="text-amber-800">«{etiqueta}» dio {conComa(disponible)}, pero ese resultado no es apto para diseño. Corrige sus datos y tráelo.</p>
      ) : hay ? (
        <button type="button" onClick={onTraer} className="min-h-10 text-left text-navy-600 underline underline-offset-2 hover:text-navy-900">
          Traer {conComa(disponible)} de «{etiqueta}»
        </button>
      ) : (
        !origen && <p>Escríbelo, o calcula «{etiqueta}» y tráelo de allí.</p>
      )}
    </div>
  );
}

/** De dónde salió un dato: sin registro, lo escribió el usuario. */
interface Origen {
  modulo: string;
  resultado: string;
  valor: string;
  entradas: Record<string, unknown>;
  /** Cuándo eligió el usuario conservarlo aunque el módulo de origen hubiera cambiado. */
  fijado?: string;
}

interface Calculado {
  crudas: Record<string, string>;
  entradas: Record<string, unknown>;
  datos: Record<string, unknown>;
}

interface Resultado {
  moduloId: string;
  /** Los datos como se leían en el formulario, para la memoria. */
  visibles: { etiqueta: string; valor: string }[];
  entradas: Record<string, unknown>;
  datos: Record<string, unknown>;
  origenes: Record<string, Origen | "manual">;
}

export default function PanelModulos({
  modulos,
  titulo,
  entrada,
  tabla,
  prefijoNombre,
  limiteVisible,
  columnasExtra,
}: {
  modulos: ModuloSpec[];
  titulo: string;
  /** Una línea: qué se resuelve en esta pantalla. */
  entrada: string;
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
  // Último cálculo de cada módulo, para llevar un resultado a otro sin copiarlo a mano.
  const [calculados, setCalculados] = useState<Record<string, Calculado>>({});
  const [origenes, setOrigenes] = useState<Record<string, Record<string, Origen>>>({});
  const vigente = (id: string): Calculado | null => {
    const c = calculados[id];
    return c && JSON.stringify(c.crudas) === JSON.stringify(formState[id]) ? c : null;
  };
  /** El módulo de origen ya no tiene el cálculo del que salió el valor. Se comparan sus entradas: el mismo número puede salir de otros datos. */
  const vencido = (o: Origen | undefined): boolean => {
    if (!o || o.fijado) return false;
    const c = vigente(o.modulo);
    return !c || JSON.stringify(c.entradas) !== JSON.stringify(o.entradas) || String(c.datos[o.resultado]) !== o.valor;
  };
  const fijar = (key: string) =>
    setOrigenes((prev) => ({ ...prev, [activeId]: { ...prev[activeId], [key]: { ...prev[activeId][key], fijado: new Date().toISOString() } } }));
  // Un guardado que termina tarde solo marca «Guardado» si su resultado sigue en pantalla.
  const enPantalla = useRef<Resultado | null>(null);
  enPantalla.current = resultado;

  const handleField = (key: string, v: string) => {
    setFormState((prev) => ({ ...prev, [activeId]: { ...prev[activeId], [key]: v } }));
    setOrigenes((prev) => {
      const resto = { ...prev[activeId] };
      delete resto[key];
      return { ...prev, [activeId]: resto };
    });
    // También mientras calcula: la respuesta será de los datos que se enviaron, no de los que se ven.
    if (resultado || loading) setDesactualizado(true);
  };

  const traer = (campo: CampoSpec, c: Calculado) => {
    const { modulo, resultado: nombre } = campo.desde!;
    const valor = String(c.datos[nombre]);
    handleField(campo.key, valor);
    setOrigenes((prev) => ({ ...prev, [activeId]: { ...prev[activeId], [campo.key]: { modulo, resultado: nombre, valor, entradas: c.entradas } } }));
  };

  const cargarEjemplo = () => {
    setOrigenes((prev) => ({ ...prev, [activeId]: {} }));
    setFormState((prev) => ({ ...prev, [activeId]: { ...defaultsFor(active.fields), ...active.ejemplo } }));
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
    const viejos = modulo.fields.filter((f) => f.desde && campoVisible(f, values) && vencido(origenes[modulo.id]?.[f.key]));
    if (viejos.length > 0) {
      const de = (f: CampoSpec) => modulos.find((m) => m.id === f.desde!.modulo)?.label ?? f.desde!.modulo;
      setError(`${viejos.map((f) => `«${f.label}» viene de «${de(f)}», que cambió`).join("; ")}. Tráelo otra vez o elige seguir con ese valor como dato fijo.`);
      return;
    }
    const visibles = datosVisibles(modulo, values);
    const deDonde = Object.fromEntries(modulo.fields.filter((f) => f.desde).map((f) => [f.key, origenes[modulo.id]?.[f.key] ?? ("manual" as const)]));
    setLoading(true);
    try {
      const datos = await modulo.submit(entradas);
      if (id !== peticion.current) return;
      setResultado({ moduloId: modulo.id, entradas, datos, visibles, origenes: deDonde });
      setCalculados((prev) => ({ ...prev, [modulo.id]: { crudas: values, entradas, datos } }));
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
      const version = versionDe(resultado.datos, grupoMotor(tabla, modulo.id));
      const { data: session } = await supabase.auth.getSession();
      const userId = session.session?.user.id;
      if (!userId) throw new Error("Debes iniciar sesión para guardar en Proyectos.");

      // Se guardan las entradas con que se calculó, no lo que tenga el formulario ahora.
      const { error: insertError } = await supabase.from(tabla).insert({
        user_id: userId,
        nombre_proyecto: nombreProyecto || `${prefijoNombre} · ${modulo.label}`,
        entradas: resultado.entradas,
        resultados: resultado.datos,
        notas: { modulo: modulo.id, ...notasDeSupuestos(resultado.datos), ...(version ? { version_motor: version } : {}), ...(Object.keys(resultado.origenes).length ? { origenes: resultado.origenes } : {}), ...(modulo.informe ? { datos: resultado.visibles } : {}) },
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
    <div className="flex w-full max-w-4xl flex-col gap-4 px-4 py-6 lg:px-8">
      <header>
        <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">{titulo}</h1>
        <p className="mt-1 text-sm text-concrete-400">{entrada}</p>
      </header>

      <div className="flex flex-wrap gap-2">
        {visibles.map((m) => (
          <button
            key={m.id}
            type="button"
            aria-pressed={activeId === m.id}
            onClick={() => handleSelectModule(m.id)}
            className={clsx(
              "min-h-10 rounded-lg border px-3 text-sm transition",
              activeId === m.id ? "border-navy-700 bg-navy-700 font-medium text-white" : "border-concrete-700 text-concrete-300 hover:border-concrete-500 hover:text-concrete-100"
            )}
          >
            {m.label}
          </button>
        ))}
        {modulos.length > limite && (
          <button
            type="button"
            aria-expanded={mostrarTodos}
            onClick={() => setMostrarTodos((v) => !v)}
            className="flex min-h-10 items-center gap-1 rounded-lg px-3 text-sm text-navy-600 hover:text-navy-900"
          >
            {mostrarTodos ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            {mostrarTodos ? "Ver menos" : "Ver todos"}
          </button>
        )}
      </div>

      <div>
        <h2 className="text-lg font-semibold text-concrete-50">{active.label}</h2>
        <p className="mt-0.5 text-sm text-concrete-300">{active.descripcion}</p>
        <p className="mt-0.5 text-xs text-navy-600">{active.normaRef}</p>
        {active.ejemplo && (
          <button type="button" onClick={cargarEjemplo} className="mt-1 min-h-10 text-sm text-navy-600 underline underline-offset-2 hover:text-navy-900">
            Llenar con un ejemplo
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 rounded-xl border border-concrete-700 bg-concrete-900 p-4">
        {active.fields
          .filter((f) => campoVisible(f, values))
          .map((f, i, visibles) => (
            <Fragment key={f.key}>
            {f.seccion && f.seccion !== visibles[i - 1]?.seccion && (
              <h3 className={clsx("col-span-2 text-sm font-semibold text-navy-700", i > 0 && "mt-2 border-t border-concrete-700 pt-3")}>{f.seccion}</h3>
            )}
            <div className={f.type === "pairs" || (f.type === "select" && f.options && f.options.length > 3) ? "col-span-2" : ""}>
              <Campo field={f} value={values[f.key] ?? ""} onChange={(v) => handleField(f.key, v)} />
              {f.desde && (
                <TraerDeOtroModulo
                  etiqueta={modulos.find((m) => m.id === f.desde!.modulo)?.label ?? f.desde.modulo}
                  origen={origenes[activeId]?.[f.key]}
                  vencido={vencido(origenes[activeId]?.[f.key])}
                  onFijar={() => fijar(f.key)}
                  disponible={vigente(f.desde.modulo)?.datos[f.desde.resultado]}
                  rechazado={noApto(vigente(f.desde.modulo)?.datos)}
                  onTraer={() => traer(f, vigente(f.desde!.modulo)!)}
                />
              )}
            </div>
            </Fragment>
          ))}
      </div>

      <button
        onClick={handleCalcular}
        disabled={loading}
        className="flex min-h-11 items-center justify-center gap-2 rounded-xl bg-bronze-500 px-6 text-sm font-semibold text-white transition hover:bg-bronze-600 disabled:opacity-60 sm:self-start"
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
          <SupuestosDelMotor datos={resultadoVisible.datos} nombres={nombresDe(active)} />
          {active.informe ? (
            <VistaInforme informe={active.informe(resultadoVisible.datos, resultadoVisible.entradas)} titulo={active.label} proyecto={nombreProyecto || `${prefijoNombre} · ${active.label}`} datos={[...resultadoVisible.visibles, ...filasDeSupuestos(resultadoVisible.datos, nombresDe(active))]} />
          ) : (
            <ResultView data={resultadoVisible.datos} />
          )}

          <div className="mt-4 border-t border-concrete-800 pt-3 flex flex-col gap-2">
            <div className="flex gap-2">
              <input
                type="text"
                aria-label="Nombre del proyecto"
                value={nombreProyecto}
                onChange={(e) => {
                  setNombreProyecto(e.target.value);
                  setSaved(false); // con otro nombre sí es otro guardado
                }}
                placeholder={`${prefijoNombre} · ${active.label}`}
                className="flex-1 bg-concrete-800 border border-concrete-700 rounded-lg px-2 py-1.5 text-xs text-concrete-100 outline-none focus:border-brand-600"
              />
              <button
                onClick={handleGuardar}
                disabled={saving || saved}
                className="flex items-center gap-1.5 text-xs bg-concrete-800 hover:bg-concrete-700 disabled:opacity-50 border border-concrete-700 rounded-lg px-3 py-1.5 text-concrete-200 transition"
              >
                {saving ? <Loader2 size={12} className="animate-spin" /> : saved ? <Check size={12} className="text-green-800" /> : <Save size={12} />}
                {saved ? "Guardado" : "Guardar en Proyectos"}
              </button>
            </div>
            {saved && <Link href="/proyectos" className="text-xs text-navy-600 underline underline-offset-2">Verlo en Proyectos</Link>}
            {saveError && <p className="text-[10px] text-red-800">{saveError}</p>}
          </div>
        </div>
      )}
    </div>
  );
}
