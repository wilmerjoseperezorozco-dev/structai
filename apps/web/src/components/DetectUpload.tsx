"use client";

import { useState, useRef, useCallback, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Camera, Upload, X, Loader2, Scan, AlertCircle, AlertTriangle, Lock } from "lucide-react";
import clsx from "clsx";
import {
  detectImage,
  calculateAPU,
  type DetectResponse,
  type DeteccionElemento,
  type APUDesglose,
  CLASE_LABEL,
  formatCOP,
} from "@/lib/api";
import { supabase } from "@/lib/supabase";

// ── Tarjeta de elemento detectado ────────────────────────────────────────────

function ElementoCard({
  el,
  onCalcular,
  simulado,
}: {
  el: DeteccionElemento;
  onCalcular: (id: string) => void;
  // Detección de prueba (el backend no tiene el modelo): no se ofrece calcular un APU sobre algo que no se detectó.
  simulado: boolean;
}) {
  const confianzaColor =
    el.confianza > 0.8
      ? "text-green-800"
      : el.confianza > 0.6
      ? "text-yellow-800"
      : "text-orange-800";

  return (
    <div className="bg-concrete-800 border border-concrete-700 rounded-xl p-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-concrete-100 text-sm">
            {CLASE_LABEL[el.clase] ?? el.clase}
          </p>
          {el.apu_sugerido_id && (
            <p className="text-xs text-concrete-400 mt-0.5">
              APU: <span className="font-mono text-brand-300">{el.apu_sugerido_id}</span>
            </p>
          )}
        </div>
        <span className={clsx("text-sm font-bold tabular-nums", confianzaColor)}>
          {(el.confianza * 100).toFixed(0)}%
        </span>
      </div>

      {el.alerta_seguridad && (
        <div className="mt-2 flex items-start gap-2 rounded-lg px-3 py-2 text-xs bg-amber-50 border border-amber-300 text-amber-800">
          <AlertTriangle size={14} className="flex-shrink-0 mt-0.5" />
          <div>
            <p>{el.alerta_seguridad}</p>
            {el.norma_ref_seguridad && (
              <p className="mt-0.5 font-mono text-[10px] opacity-80">
                📐 {el.norma_ref_seguridad}
              </p>
            )}
          </div>
        </div>
      )}

      {el.apu_sugerido_id && !simulado && (
        <button
          onClick={() => onCalcular(el.apu_sugerido_id!)}
          className="mt-2 w-full text-xs bg-brand-900 hover:bg-brand-800 border border-brand-600/50 text-brand-200 rounded-lg px-3 py-1.5 transition"
        >
          Calcular APU →
        </button>
      )}
    </div>
  );
}

// ── Panel APU inline (resultado tras detectar) ───────────────────────────────

function APUInline({ result }: { result: APUDesglose }) {
  return (
    <div className="mt-3 bg-concrete-900/80 border border-brand-700/40 rounded-xl p-3 text-xs">
      <p className="font-semibold text-brand-300 mb-2">{result.descripcion}</p>
      <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-concrete-300">
        <span>Materiales</span>
        <span className="text-right tabular-nums">{formatCOP(result.costo_materiales)}</span>
        <span>Mano de obra</span>
        <span className="text-right tabular-nums">{formatCOP(result.costo_mano_obra)}</span>
        <span>Equipo</span>
        <span className="text-right tabular-nums">{formatCOP(result.costo_equipo)}</span>
        <span>AIU</span>
        <span className="text-right tabular-nums">{formatCOP(result.aiu)}</span>
      </div>
      <div className="border-t border-concrete-700 mt-2 pt-2 flex justify-between items-center">
        <span className="font-bold text-concrete-50">PU ({result.unidad})</span>
        <span className="font-bold text-brand-300 text-sm tabular-nums">
          {formatCOP(result.precio_unitario)}
        </span>
      </div>
      <p className="text-concrete-500 mt-1.5 font-mono text-[10px] break-all">
        UUID: {result.uuid_trazabilidad}
      </p>
    </div>
  );
}

// ── Componente principal ──────────────────────────────────────────────────────

export default function DetectUpload() {
  const router = useRouter();
  const [preview, setPreview] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<DetectResponse | null>(null);
  const [apuResults, setApuResults] = useState<Record<string, APUDesglose>>({});
  const [loadingDetect, setLoadingDetect] = useState(false);
  const [loadingApu, setLoadingApu] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [needsAuth, setNeedsAuth] = useState(false);

  // /detect y /apu/calculate exigen un usuario autenticado — sin este
  // chequeo, el panel dejaba subir/analizar la foto y mostraba el error
  // crudo del backend ("Falta el header Authorization").
  const hasSession = useCallback(async () => {
    const { data: { session } } = await supabase.auth.getSession();
    return !!session;
  }, []);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  // Ref (no state) solo para poder revocar la URL vigente al desmontar sin
  // depender de `preview` en el efecto ni disparar un setState en cleanup.
  const previewRef = useRef<string | null>(null);
  // Cada análisis lleva un número: si la foto cambia o se quita mientras se analiza, la respuesta vieja se descarta.
  const ultimoAnalisis = useRef(0);

  // Fuga de memoria real encontrada en el repaso general 2026-08-26:
  // URL.createObjectURL(f) nunca se liberaba con revokeObjectURL(), ni al
  // reemplazar la foto por otra ni al desmontar el componente. Impacto bajo
  // en una sesión corta con una imagen a la vez, pero es una referencia de
  // blob real que el navegador nunca libera por sí solo.
  const handleFile = useCallback((f: File) => {
    if (!f.type.startsWith("image/")) {
      setError("Solo se aceptan imágenes JPG/PNG/WebP");
      return;
    }
    ultimoAnalisis.current++;
    setLoadingDetect(false);
    setFile(f);
    setResult(null);
    setApuResults({});
    setError(null);
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    const url = URL.createObjectURL(f);
    previewRef.current = url;
    setPreview(url);
  }, []);

  // Cubre el caso de navegar fuera de la página con una foto todavía
  // cargada — sin esto, esa última URL nunca se revocaba.
  useEffect(() => {
    return () => {
      if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    };
  }, []);

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) handleFile(f);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const f = e.dataTransfer.files[0];
    if (f) handleFile(f);
  };

  const analyze = async () => {
    if (!file) return;
    if (!(await hasSession())) {
      setNeedsAuth(true);
      return;
    }
    setNeedsAuth(false);
    setLoadingDetect(true);
    setError(null);
    const n = ++ultimoAnalisis.current;
    try {
      const res = await detectImage(file);
      if (n === ultimoAnalisis.current) setResult(res);
    } catch (e: unknown) {
      if (n === ultimoAnalisis.current) setError(e instanceof Error ? e.message : "Error en detección");
    } finally {
      if (n === ultimoAnalisis.current) setLoadingDetect(false);
    }
  };

  const calcularAPU = async (id: string) => {
    if (!(await hasSession())) {
      setNeedsAuth(true);
      return;
    }
    setNeedsAuth(false);
    setLoadingApu(id);
    try {
      const res = await calculateAPU(id, 1);
      setApuResults((prev) => ({ ...prev, [id]: res }));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Error calculando APU");
    } finally {
      setLoadingApu(null);
    }
  };

  const reset = () => {
    ultimoAnalisis.current++;
    setLoadingDetect(false);
    if (previewRef.current) {
      URL.revokeObjectURL(previewRef.current);
      previewRef.current = null;
    }
    setPreview(null);
    setFile(null);
    setResult(null);
    setApuResults({});
    setError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
    if (cameraInputRef.current) cameraInputRef.current.value = "";
  };

  return (
    <div className="flex flex-col gap-3 h-full overflow-y-auto px-4 py-4">
      <h2 className="text-sm font-semibold text-concrete-300 uppercase tracking-wide">
        Detección Estructural
      </h2>

      {/* Zona drop / preview */}
      {!preview ? (
        <div
          onDrop={onDrop}
          onDragOver={(e) => e.preventDefault()}
          className="border-2 border-dashed border-concrete-600 hover:border-brand-500 rounded-2xl p-8 flex flex-col items-center gap-4 cursor-pointer transition-colors"
          onClick={() => fileInputRef.current?.click()}
        >
          <div className="w-14 h-14 rounded-full bg-concrete-800 flex items-center justify-center">
            <Scan size={28} className="text-brand-400" />
          </div>
          <div className="text-center">
            <p className="text-concrete-200 font-medium text-sm">
              Arrastra una foto o toca para subir
            </p>
            <p className="text-concrete-500 text-xs mt-1">
              Columnas · Vigas · Muros · Zapatas · Placas
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={(e) => { e.stopPropagation(); fileInputRef.current?.click(); }}
              className="flex items-center gap-2 bg-concrete-800 hover:bg-concrete-700 border border-concrete-600 text-concrete-200 text-xs px-4 py-2 rounded-xl transition"
            >
              <Upload size={14} /> Galería
            </button>
            <button
              onClick={(e) => { e.stopPropagation(); cameraInputRef.current?.click(); }}
              className="flex items-center gap-2 bg-brand-900 hover:bg-brand-800 border border-brand-600 text-brand-200 text-xs px-4 py-2 rounded-xl transition"
            >
              <Camera size={14} /> Cámara
            </button>
          </div>
        </div>
      ) : (
        <div className="relative rounded-2xl overflow-hidden">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={preview}
            alt="Imagen a analizar"
            className="w-full object-cover max-h-52 rounded-2xl"
          />
          <button
            type="button"
            aria-label="Quitar la foto"
            onClick={reset}
            className="absolute top-2 right-2 w-11 h-11 rounded-full bg-concrete-900/80 hover:bg-red-50 flex items-center justify-center transition"
          >
            <X size={14} className="text-concrete-50" />
          </button>
        </div>
      )}

      {/* Inputs ocultos */}
      <input ref={fileInputRef} type="file" accept="image/*" className="hidden" onChange={onFileChange} />
      <input ref={cameraInputRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={onFileChange} />

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 bg-red-50 border border-red-300 rounded-xl px-3 py-2 text-xs text-red-800">
          <AlertCircle size={14} />
          {error}
        </div>
      )}

      {needsAuth && (
        <div className="flex items-center justify-between gap-3 bg-brand-900/30 border border-brand-700 rounded-xl px-3 py-2 text-xs text-brand-200">
          <span className="flex items-center gap-2"><Lock size={14} /> Necesitas iniciar sesión para usar la detección.</span>
          <button
            onClick={() => router.push("/login")}
            className="flex-shrink-0 text-brand-300 hover:text-brand-100 font-semibold underline underline-offset-2"
          >
            Ingresar
          </button>
        </div>
      )}

      {/* Botón analizar */}
      {preview && !result && (
        <button
          onClick={analyze}
          disabled={loadingDetect}
          className="w-full flex items-center justify-center gap-2 bg-brand-600 hover:bg-brand-500 disabled:bg-concrete-700 disabled:cursor-not-allowed text-ink-950 disabled:text-concrete-400 font-semibold text-sm rounded-xl py-3 transition"
        >
          {loadingDetect ? (
            <><Loader2 size={16} className="animate-spin" /> Analizando con IA…</>
          ) : (
            <><Scan size={16} /> Detectar elementos</>
          )}
        </button>
      )}

      {/* Resultados detección */}
      {result && (
        <div>
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs font-semibold text-concrete-300 uppercase tracking-wide">
              {result.elementos_detectados.length} elemento
              {result.elementos_detectados.length !== 1 && "s"} detectado
              {result.elementos_detectados.length !== 1 && "s"}
            </p>
            <span className={clsx(
              "text-[10px] px-2 py-0.5 rounded-full font-mono",
              result.modo === "onnx"
                ? "bg-green-50 text-green-800 border border-green-300"
                : "bg-yellow-50 text-yellow-800 border border-yellow-300"
            )}>
              {result.modo === "onnx" ? "Modelo ONNX" : "Prueba, sin modelo"}
            </span>
          </div>

          {result.modo !== "onnx" && (
            <p role="alert" className="mb-2 rounded-xl border border-yellow-300 bg-yellow-50 px-3 py-2 text-xs text-yellow-800">
              El modelo de detección no está cargado en este servidor: estos elementos son de prueba, no salen de tu foto.
              Por eso no se ofrece calcular su APU.
            </p>
          )}

          {result.elementos_detectados.length === 0 ? (
            <p className="text-concrete-400 text-sm text-center py-4">
              No se detectaron elementos estructurales reconocidos.
            </p>
          ) : (
            <div className="space-y-3">
              {result.elementos_detectados.map((el, i) => (
                <div key={i}>
                  <ElementoCard
                    el={el}
                    simulado={result.modo !== "onnx"}
                    onCalcular={(id) => {
                      if (loadingApu === id) return;
                      calcularAPU(id);
                    }}
                  />
                  {loadingApu === el.apu_sugerido_id && (
                    <div className="mt-2 flex items-center gap-2 text-xs text-brand-400 px-1">
                      <Loader2 size={12} className="animate-spin" /> Calculando APU…
                    </div>
                  )}
                  {el.apu_sugerido_id && apuResults[el.apu_sugerido_id] && (
                    <APUInline result={apuResults[el.apu_sugerido_id]} />
                  )}
                </div>
              ))}
            </div>
          )}

          <p className="text-xs text-concrete-500 mt-2 text-right">
            {result.latencia_ms} ms · {result.modelo_version}
          </p>

          <button
            onClick={reset}
            className="mt-3 w-full text-xs text-concrete-400 hover:text-concrete-200 border border-concrete-700 hover:border-concrete-500 rounded-xl py-2 transition"
          >
            Analizar otra foto
          </button>
        </div>
      )}
    </div>
  );
}
