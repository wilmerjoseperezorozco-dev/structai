"use client";

import { Camera, Loader2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { MAX_FOTOS, descartar, guardarEnEquipo, leerDelEquipo, reducir } from "@/lib/fotos";

function Miniatura({ id, n, quitar }: { id: string; n: number; quitar: () => void }) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    let creada: string | null = null;
    let vivo = true;
    leerDelEquipo(id).then((b) => { if (vivo && b) { creada = URL.createObjectURL(b); setUrl(creada); } }).catch(() => undefined);
    return () => { vivo = false; if (creada) URL.revokeObjectURL(creada); };
  }, [id]);
  return (
    <li className="relative h-20 w-20 overflow-hidden rounded-lg border border-concrete-700 bg-concrete-800">
      {/* eslint-disable-next-line @next/next/no-img-element -- imagen del equipo, no pasa por el servidor */}
      {url && <img src={url} width={80} height={80} alt={`Foto ${n} de la nota`} className="h-full w-full object-cover" />}
      <button type="button" aria-label={`Quitar la foto ${n}`} onClick={quitar}
        className="absolute right-0 top-0 grid h-9 w-9 place-items-center rounded-bl-lg bg-navy-900 text-white hover:bg-red-800"><X size={15} aria-hidden /></button>
    </li>
  );
}

/** `agregar` y `quitar` reciben un id: la lista vive en el borrador, que puede cambiar mientras una foto se reduce. */
export function FotosNota({ fotos, agregar, quitar, alPreparar }: { fotos: string[]; agregar: (id: string) => void; quitar: (id: string) => void; alPreparar: (si: boolean) => void }) {
  const entrada = useRef<HTMLInputElement>(null);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const elegir = async (archivos: File[]) => {
    setError(null);
    setOcupado(true);
    alPreparar(true);
    const caben = MAX_FOTOS - fotos.length;
    try {
      for (const a of archivos.slice(0, caben)) {
        const foto = await reducir(a);
        const id = crypto.randomUUID();
        await guardarEnEquipo(id, foto);
        agregar(id);
      }
      if (archivos.length > caben) setError(`Caben ${MAX_FOTOS} fotos por nota. Pon las demás en otra nota.`);
    } catch (e) {
      setError(e instanceof Error && !(e instanceof DOMException) ? e.message : "No hay espacio en este equipo para guardar la foto.");
    } finally {
      setOcupado(false);
      alPreparar(false);
    }
  };
  return (
    <div className="mt-2">
      {fotos.length > 0 && <ul className="mb-2 flex flex-wrap gap-2">{fotos.map((id, i) => <Miniatura key={id} id={id} n={i + 1} quitar={() => { quitar(id); void descartar([id]); }} />)}</ul>}
      <input ref={entrada} type="file" accept="image/*" multiple className="hidden" onChange={(e) => { const fs = Array.from(e.target.files ?? []); e.target.value = ""; if (fs.length) void elegir(fs); }} />
      <button type="button" disabled={ocupado || fotos.length >= MAX_FOTOS} onClick={() => entrada.current?.click()}
        className="inline-flex min-h-11 items-center gap-2 rounded-lg px-2 text-sm font-medium text-navy-700 hover:bg-concrete-800 disabled:opacity-60">
        {ocupado ? <Loader2 size={16} className="animate-spin" aria-hidden /> : <Camera size={16} aria-hidden />} {ocupado ? "Preparando la foto…" : "Agregar foto"}
      </button>
      {error && <p role="alert" className="mt-1 text-sm text-red-800">{error}</p>}
    </div>
  );
}
