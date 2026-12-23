import { mensajeDeError } from "@/lib/error-api";
import { supabase } from "@/lib/supabase";

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const SILENCIO = "structai_sonidos_apagados";

/** Manda la nota de voz a la API y devuelve el texto. Lanza un Error con un mensaje para el usuario. */
export async function transcribir(audio: Blob): Promise<string> {
  const { data } = await supabase.auth.getSession();
  if (!data.session) throw new Error("Inicia sesión para dictar.");
  const form = new FormData();
  form.append("audio", audio, "nota");
  let res: Response;
  try {
    res = await fetch(`${BASE}/voz/transcribir`, { method: "POST", headers: { Authorization: `Bearer ${data.session.access_token}` }, body: form });
  } catch {
    throw new Error("No hay conexión para convertir la nota en texto.");
  }
  const cuerpo = await res.json().catch(() => null);
  if (res.status === 404) throw new Error("El dictado todavía no está activo. Escribe la nota a mano.");
  if (!res.ok) throw new Error(mensajeDeError(cuerpo, res.status));
  return String((cuerpo as { texto?: unknown } | null)?.texto ?? "");
}

export function sonidosActivos(): boolean {
  try { return localStorage.getItem(SILENCIO) !== "1"; } catch { return true; }
}

export function activarSonidos(si: boolean): void {
  try { if (si) localStorage.removeItem(SILENCIO); else localStorage.setItem(SILENCIO, "1"); } catch { /* sin almacenamiento: vale para esta visita */ }
}

// Dos notas cortas por aviso: suben al empezar o terminar bien, bajan al cortar o fallar.
const TONOS = { grabar: [523, 784], parar: [784, 523], listo: [659, 988], error: [330, 220] } as const;
let contexto: AudioContext | null = null;

/** Suena solo después de una acción del usuario, nunca al abrir una página. */
export function sonar(cual: keyof typeof TONOS): void {
  if (!sonidosActivos() || typeof AudioContext === "undefined") return;
  try {
    contexto ??= new AudioContext();
    void contexto.resume();
    const t0 = contexto.currentTime;
    TONOS[cual].forEach((hz, i) => {
      const nota = contexto!.createOscillator();
      const volumen = contexto!.createGain();
      const t = t0 + i * 0.09;
      nota.frequency.value = hz;
      volumen.gain.setValueAtTime(0.0001, t);
      volumen.gain.exponentialRampToValueAtTime(0.08, t + 0.015);
      volumen.gain.exponentialRampToValueAtTime(0.0001, t + 0.14);
      nota.connect(volumen).connect(contexto!.destination);
      nota.start(t);
      nota.stop(t + 0.15);
    });
  } catch { /* el sonido es un adorno: si falla, no pasa nada */ }
}
