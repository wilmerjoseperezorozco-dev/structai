"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Clock, Loader2, XCircle } from "lucide-react";
import { supabase } from "@/lib/supabase";

// Vuelta de Wompi (#210). El id de la dirección solo dice cuál pago mirar; el resultado es el que la API ya registró. Sin id se
// muestra el último.

type Estado = "PENDING" | "APPROVED" | "DECLINED" | "VOIDED" | "ERROR";
type Vista = "consultando" | "pendiente" | "sin_pago" | "sin_activar" | "vencido" | "sin_consulta" | Estado;
const INTENTOS = 20;
const CADA_MS = 3000;
const FALLOS = 5; // seguidos: sin conexión no se deja al usuario esperando el minuto completo

const TEXTO: Record<Exclude<Vista, "consultando">, { titulo: string; detalle: string; tono: "bien" | "mal" | "espera" }> = {
  APPROVED: { titulo: "Pago aprobado", detalle: "Tu plan Pro ya está activo.", tono: "bien" },
  sin_activar: { titulo: "Pago aprobado, plan por activar", detalle: "Recibimos el pago, pero no pudimos sumar los días a tu plan. Escríbenos a ventas@structai.online y lo resolvemos.", tono: "espera" },
  vencido: { titulo: "Ese pago ya se usó", detalle: "Los días que compraste terminaron. Puedes volver a pagar cuando quieras.", tono: "mal" },
  DECLINED: { titulo: "El pago fue rechazado", detalle: "Tu banco o Wompi no lo aprobó. Puedes intentarlo con otro medio de pago.", tono: "mal" },
  ERROR: { titulo: "El pago no se completó", detalle: "Hubo un error en el medio de pago. Puedes intentarlo de nuevo.", tono: "mal" },
  VOIDED: { titulo: "El pago fue anulado", detalle: "Los días de ese pago ya no están en tu plan.", tono: "mal" },
  PENDING: { titulo: "Esperando la confirmación", detalle: "Algunos medios, como PSE, tardan unos minutos.", tono: "espera" },
  pendiente: { titulo: "Todavía sin confirmar", detalle: "Puedes cerrar esta página: tu plan se activa solo cuando Wompi confirme. Si pasa un día y sigues en Gratis, escríbenos con el comprobante a ventas@structai.online.", tono: "espera" },
  sin_consulta: { titulo: "No pudimos consultar tu pago", detalle: "Puede ser tu conexión. Si pagaste, el pago no se pierde: vuelve a consultar en un momento.", tono: "espera" },
  sin_pago: { titulo: "No encontramos un pago en tu cuenta", detalle: "Si pagaste con otra cuenta, entra con ella. Si no, escríbenos con el comprobante a ventas@structai.online.", tono: "mal" },
};

export default function PagoPage() {
  const [vista, setVista] = useState<Vista>("consultando");
  const [ronda, setRonda] = useState(0);

  useEffect(() => {
    let reloj: ReturnType<typeof setTimeout> | undefined;
    let vivo = true;
    let fallos = 0;
    const id = new URLSearchParams(window.location.search).get("id");
    const consultar = async (n: number) => {
      const pagos = supabase.from("pagos").select("estado, dias_aplicados, vigente_hasta");
      const { data, error } = await (id ? pagos.eq("transaccion_id", id) : pagos).order("creado_en", { ascending: false }).limit(1).maybeSingle();
      if (!vivo) return;
      fallos = error ? fallos + 1 : 0;
      if (fallos >= FALLOS) return setVista("sin_consulta");
      const estado = data?.estado as Estado | undefined;
      // Con id, que no haya fila es normal: el aviso de Wompi todavía no llega.
      if (!error && !estado && !id) return setVista("sin_pago");
      if (data && estado === "APPROVED" && !data.dias_aplicados) return setVista("sin_activar");
      if (data && estado === "APPROVED" && new Date(data.vigente_hasta) <= new Date()) return setVista("vencido");
      if (estado && estado !== "PENDING") return setVista(estado);
      if (n >= INTENTOS) return setVista(error ? "sin_consulta" : "pendiente");
      if (!error) setVista("PENDING");
      reloj = setTimeout(() => void consultar(n + 1), CADA_MS);
    };
    void consultar(1);
    return () => { vivo = false; clearTimeout(reloj); };
  }, [ronda]);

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
      {vista === "sin_consulta" && (
        <button type="button" onClick={() => { setVista("consultando"); setRonda((r) => r + 1); }}
          className="mr-3 mt-6 inline-flex min-h-11 items-center rounded-xl bg-navy-900 px-5 text-sm font-semibold text-white hover:bg-navy-700">Volver a consultar</button>
      )}
      <Link href={tono === "mal" ? "/pricing" : "/dashboard"} className="mt-6 inline-flex min-h-11 items-center rounded-xl bg-navy-900 px-5 text-sm font-semibold text-white hover:bg-navy-700">
        {tono === "mal" ? "Volver a los planes" : "Ir a Inicio"}
      </Link>
    </div>
  );
}
