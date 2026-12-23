"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Clock, Loader2, XCircle } from "lucide-react";
import { supabase } from "@/lib/supabase";

// Vuelta de Wompi (#210). La dirección trae el id de la transacción, pero no prueba nada: se muestra lo que la API ya registró
// con el aviso firmado.

type Estado = "PENDING" | "APPROVED" | "DECLINED" | "VOIDED" | "ERROR";
type Vista = "consultando" | "pendiente" | "sin_pago" | Estado;
const INTENTOS = 20;
const CADA_MS = 3000;

const TEXTO: Record<Exclude<Vista, "consultando">, { titulo: string; detalle: string; tono: "bien" | "mal" | "espera" }> = {
  APPROVED: { titulo: "Pago aprobado", detalle: "Tu plan Pro ya está activo.", tono: "bien" },
  DECLINED: { titulo: "El pago fue rechazado", detalle: "Tu banco o Wompi no lo aprobó. Puedes intentarlo con otro medio de pago.", tono: "mal" },
  ERROR: { titulo: "El pago no se completó", detalle: "Hubo un error en el medio de pago. Puedes intentarlo de nuevo.", tono: "mal" },
  VOIDED: { titulo: "El pago fue anulado", detalle: "Los días de ese pago ya no están en tu plan.", tono: "mal" },
  PENDING: { titulo: "Esperando la confirmación", detalle: "Algunos medios, como PSE, tardan unos minutos.", tono: "espera" },
  pendiente: { titulo: "Todavía sin confirmar", detalle: "Puedes cerrar esta página: tu plan se activa solo cuando Wompi confirme. Si pasa un día y sigues en Gratis, escríbenos con el comprobante a ventas@structai.online.", tono: "espera" },
  sin_pago: { titulo: "No encontramos un pago en tu cuenta", detalle: "Si pagaste con otra cuenta, entra con ella. Si no, escríbenos con el comprobante a ventas@structai.online.", tono: "mal" },
};

export default function PagoPage() {
  const [vista, setVista] = useState<Vista>("consultando");

  useEffect(() => {
    let reloj: ReturnType<typeof setTimeout> | undefined;
    let vivo = true;
    const consultar = async (n: number) => {
      const { data, error } = await supabase.from("pagos").select("estado").order("creado_en", { ascending: false }).limit(1).maybeSingle();
      if (!vivo) return;
      const estado = data?.estado as Estado | undefined;
      if (!error && !estado) return setVista("sin_pago");
      if (estado && estado !== "PENDING") return setVista(estado);
      if (n >= INTENTOS) return setVista("pendiente");
      setVista("PENDING");
      reloj = setTimeout(() => void consultar(n + 1), CADA_MS);
    };
    void consultar(1);
    return () => { vivo = false; clearTimeout(reloj); };
  }, []);

  if (vista === "consultando") {
    return <p role="status" className="flex items-center justify-center gap-2 px-4 py-24 text-sm text-concrete-400"><Loader2 size={18} className="animate-spin" aria-hidden /> Consultando tu pago…</p>;
  }
  const { titulo, detalle, tono } = TEXTO[vista];
  const Icono = tono === "bien" ? CheckCircle2 : tono === "mal" ? XCircle : Clock;
  return (
    <div className="mx-auto max-w-lg px-4 py-16 text-center">
      <Icono size={44} aria-hidden className={`mx-auto ${tono === "bien" ? "text-green-800" : tono === "mal" ? "text-red-800" : "text-navy-600"}`} />
      <div role="status">
        <h1 className="mt-4 text-2xl font-semibold text-navy-900">{titulo}</h1>
        <p className="mt-2 text-sm leading-relaxed text-concrete-300">{detalle}</p>
      </div>
      <Link href={tono === "mal" ? "/pricing" : "/dashboard"} className="mt-6 inline-flex min-h-11 items-center rounded-xl bg-navy-900 px-5 text-sm font-semibold text-white hover:bg-navy-700">
        {tono === "mal" ? "Volver a los planes" : "Ir a Inicio"}
      </Link>
    </div>
  );
}
