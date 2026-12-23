"use client";

import { Square, Volume2 } from "lucide-react";
import { useEffect, useState } from "react";
import { textoHablado } from "@/lib/texto-hablado";

/** Lee la respuesta con la voz del equipo. Si no hay una voz en español no aparece: otra voz leería las cifras en otro idioma. */
export function Escuchar({ texto }: { texto: string }) {
  const [voz, setVoz] = useState<SpeechSynthesisVoice | null>(null);
  const [leyendo, setLeyendo] = useState(false);
  useEffect(() => {
    const s = window.speechSynthesis;
    if (!s) return;
    const buscar = () => {
      const es = s.getVoices().filter((v) => v.lang.toLowerCase().startsWith("es"));
      setVoz(es.find((v) => /es[-_]co/i.test(v.lang)) ?? es.find((v) => /es[-_](us|mx|419)/i.test(v.lang)) ?? es[0] ?? null);
    };
    buscar();
    s.addEventListener?.("voiceschanged", buscar);
    return () => s.removeEventListener?.("voiceschanged", buscar);
  }, []);
  useEffect(() => { if (leyendo) return () => window.speechSynthesis.cancel(); }, [leyendo]);
  if (!voz) return null;

  const alternar = () => {
    window.speechSynthesis.cancel();
    if (leyendo) { setLeyendo(false); return; }
    // Por frases: varios navegadores cortan un texto largo a la mitad.
    const frases = textoHablado(texto).match(/[^.!?]+(?:[.!?](?!\s|$)[^.!?]*)*[.!?]*/g) ?? [];
    if (!frases.length) return;
    frases.forEach((f, i) => {
      const u = new SpeechSynthesisUtterance(f.trim());
      u.voice = voz; u.lang = voz.lang;
      if (i === frases.length - 1) u.onend = () => setLeyendo(false);
      window.speechSynthesis.speak(u);
    });
    setLeyendo(true);
  };
  const Icono = leyendo ? Square : Volume2;
  return (
    <button type="button" onClick={alternar} className="inline-flex min-h-8 items-center gap-1.5 rounded-lg px-1.5 text-xs text-concrete-400 hover:bg-concrete-800 hover:text-navy-700">
      <Icono size={14} aria-hidden /> {leyendo ? "Detener" : "Escuchar"}
    </button>
  );
}
