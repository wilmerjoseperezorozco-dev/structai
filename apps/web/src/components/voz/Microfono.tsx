"use client";

import clsx from "clsx";
import { Loader2, Mic, Square } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { sonar, transcribir } from "@/lib/voz";

const MAX_S = 180;
const PERMISO = "structai_voz_autorizada";
const FORMATOS = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"];

function motivo(e: unknown): string {
  const nombre = e instanceof DOMException ? e.name : "";
  if (nombre === "NotAllowedError") return "El navegador tiene bloqueado el micrófono. Permítelo en el candado de la barra de direcciones.";
  if (nombre === "NotFoundError") return "No encontramos un micrófono en este equipo.";
  return e instanceof Error && !nombre ? e.message : "No se pudo grabar en este navegador.";
}

/** Graba, convierte en texto y lo entrega. Nunca envía ni guarda nada por su cuenta: el texto queda a la vista para corregirlo. */
export function Microfono({ alTexto, grande = false, desactivado = false }: { alTexto: (texto: string) => void; grande?: boolean; desactivado?: boolean }) {
  const [estado, setEstado] = useState<"quieto" | "pidiendo" | "grabando" | "escribiendo">("quieto");
  const [segundos, setSegundos] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [preguntar, setPreguntar] = useState(false);
  const grabadora = useRef<MediaRecorder | null>(null);
  const pista = useRef<MediaStream | null>(null);
  const vivo = useRef(true);
  const entregar = useRef(alTexto);
  entregar.current = alTexto;

  const soltar = useCallback(() => { pista.current?.getTracks().forEach((t) => t.stop()); pista.current = null; }, []);
  const parar = useCallback(() => { if (grabadora.current?.state === "recording") grabadora.current.stop(); }, []);

  // Al salir de la pantalla se apaga el micrófono y se descarta lo grabado.
  useEffect(() => { vivo.current = true; return () => { vivo.current = false; parar(); soltar(); }; }, [parar, soltar]);
  useEffect(() => {
    if (estado !== "grabando") return;
    const inicio = Date.now();
    const reloj = setInterval(() => {
      const s = Math.floor((Date.now() - inicio) / 1000);
      setSegundos(s);
      if (s >= MAX_S) parar();
    }, 250);
    return () => clearInterval(reloj);
  }, [estado, parar]);

  const grabar = async () => {
    setPreguntar(false); setError(null); setSegundos(0); setEstado("pidiendo");
    try {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") throw new Error("Este navegador no permite grabar. Escribe la nota a mano.");
      const flujo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } });
      if (!vivo.current) { flujo.getTracks().forEach((t) => t.stop()); return; }
      pista.current = flujo;
      const partes: Blob[] = [];
      const g = new MediaRecorder(flujo, { mimeType: FORMATOS.find((f) => MediaRecorder.isTypeSupported(f)), audioBitsPerSecond: 24_000 });
      grabadora.current = g;
      g.ondataavailable = (e) => { if (e.data.size) partes.push(e.data); };
      g.onstop = async () => {
        soltar();
        if (!vivo.current) return;
        sonar("parar"); setEstado("escribiendo");
        try {
          const texto = await transcribir(new Blob(partes, { type: g.mimeType }));
          if (vivo.current && texto) { entregar.current(texto); sonar("listo"); }
        } catch (e) {
          if (vivo.current) { setError(motivo(e)); sonar("error"); }
        } finally {
          if (vivo.current) setEstado("quieto");
        }
      };
      g.start();
      sonar("grabar"); setEstado("grabando");
    } catch (e) {
      soltar();
      if (vivo.current) { setError(motivo(e)); setEstado("quieto"); }
    }
  };

  const alPulsar = () => {
    if (estado === "grabando") { parar(); return; }
    let autorizado = false;
    try { autorizado = localStorage.getItem(PERMISO) === "1"; } catch { /* se vuelve a preguntar */ }
    if (autorizado) void grabar(); else setPreguntar(true);
  };
  const autorizar = () => { try { localStorage.setItem(PERMISO, "1"); } catch { /* vale para esta vez */ } void grabar(); };

  const grabando = estado === "grabando";
  const ocupado = estado === "pidiendo" || estado === "escribiendo";
  const reloj = `${Math.floor(segundos / 60)}:${String(segundos % 60).padStart(2, "0")}`;
  const Icono = ocupado ? Loader2 : grabando ? Square : Mic;
  return (
    <div className={clsx("relative", grande && "w-full")}>
      <button type="button" onClick={alPulsar} disabled={ocupado || (desactivado && !grabando)} aria-label={grabando ? "Terminar de dictar" : "Dictar"}
        className={clsx("inline-flex items-center justify-center gap-2 font-semibold transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500 disabled:opacity-60",
          grande ? "min-h-14 w-full rounded-xl px-5 text-base sm:w-auto" : "h-8 rounded-xl px-2 text-xs",
          grabando ? "bg-red-700 text-white hover:bg-red-800" : grande ? "bg-navy-900 text-white hover:bg-navy-700" : "text-navy-700 hover:bg-concrete-700")}>
        <Icono size={grande ? 20 : 17} className={clsx(ocupado && "animate-spin motion-reduce:animate-none")} aria-hidden />
        {grande ? (grabando ? "Terminar" : estado === "escribiendo" ? "Convirtiendo en texto…" : estado === "pidiendo" ? "Abriendo el micrófono…" : "Dictar") : null}
        {grabando && <span className="tabular-nums">{reloj}</span>}
      </button>
      <span role="status" className="sr-only">{grabando ? "Grabando" : estado === "escribiendo" ? "Convirtiendo en texto" : ""}</span>
      {preguntar && (
        <div role="dialog" aria-label="Permiso para usar tu voz"
          className={clsx("z-20 w-72 rounded-xl border border-concrete-700 bg-white p-4 text-left text-sm text-concrete-200 shadow-lg", grande ? "mt-3 w-full max-w-md" : "absolute bottom-11 right-0")}>
          <p>Para convertir tu voz en texto, el audio se envía a Groq, un proveedor fuera de Colombia. StructAI no lo guarda. Avisa a quien esté hablando cerca.</p>
          <div className="mt-3 flex gap-2">
            <button type="button" autoFocus onClick={autorizar} className="min-h-10 rounded-lg bg-navy-900 px-3 font-semibold text-white hover:bg-navy-700">Autorizar y grabar</button>
            <button type="button" onClick={() => setPreguntar(false)} className="min-h-10 rounded-lg px-3 text-concrete-300 hover:bg-concrete-800">Ahora no</button>
          </div>
        </div>
      )}
      {error && <p role="alert" className={clsx("z-20 text-sm text-red-800", grande ? "mt-3" : "absolute bottom-11 right-0 w-64 rounded-xl border border-red-300 bg-red-50 p-3")}>{error}</p>}
    </div>
  );
}
