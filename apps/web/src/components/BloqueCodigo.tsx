"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { supabase } from "@/lib/supabase";

const MARCADOR = "$TOKEN";

/**
 * Bloque de código con botón de copiar. Si el código lleva `$TOKEN` y `conToken` está activo, copia el ejemplo con el
 * token de la sesión actual; en pantalla siempre se ve el marcador, nunca el token.
 */
export default function BloqueCodigo({ codigo, conToken = false }: { codigo: string; conToken?: boolean }) {
  const [estado, setEstado] = useState<"listo" | "copiado" | "error" | "sin_sesion">("listo");

  const copiar = async () => {
    try {
      let texto = codigo;
      if (conToken && codigo.includes(MARCADOR)) {
        const { data } = await supabase.auth.getSession();
        const token = data.session?.access_token;
        if (!token) {
          setEstado("sin_sesion");
          return;
        }
        texto = codigo.split(MARCADOR).join(token);
      }
      await navigator.clipboard.writeText(texto);
      setEstado("copiado");
      setTimeout(() => setEstado("listo"), 2000);
    } catch {
      setEstado("error");
    }
  };

  const usaToken = conToken && codigo.includes(MARCADOR);

  return (
    <div className="space-y-2">
      <pre className="overflow-x-auto rounded-xl border border-concrete-700 bg-ink-950 p-3 text-xs leading-relaxed text-concrete-200">
        <code>{codigo}</code>
      </pre>
      <button
        type="button"
        onClick={copiar}
        className="flex items-center gap-2 rounded-lg bg-concrete-700 px-3 py-1.5 text-xs font-medium text-concrete-50 transition hover:bg-concrete-600"
      >
        {estado === "copiado" ? <Check size={14} className="text-brand-400" aria-hidden /> : <Copy size={14} aria-hidden />}
        {estado === "copiado" ? "Copiado" : usaToken ? "Copiar con mi token" : "Copiar"}
      </button>
      {estado === "error" && (
        <p role="alert" className="text-xs text-red-800">
          No se pudo copiar. Revisa los permisos del portapapeles del navegador.
        </p>
      )}
      {estado === "sin_sesion" && (
        <p role="alert" className="text-xs text-red-800">
          Tu sesión expiró. Vuelve a iniciar sesión para copiar el ejemplo.
        </p>
      )}
    </div>
  );
}
