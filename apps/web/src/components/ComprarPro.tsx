"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Check, Loader2 } from "lucide-react";
import clsx from "clsx";
import { COBROS_ACTIVOS, LINKS_WOMPI, PLANES, formatCOP } from "@/lib/freemium";
import { crearCobro, type Periodo } from "@/lib/pagos-api";
import { supabase } from "@/lib/supabase";

/** Compra de Pro (#210). El monto lo fija la API; si el cobro en línea no responde, se ofrece el link de pago con activación a mano. */

const { precio_mes, precio_anual } = PLANES.pro;
const OPCIONES: { id: Periodo; nombre: string; precio: number; nota: string }[] = [
  { id: "anual", nombre: "365 días", precio: precio_anual, nota: `Equivale a ${formatCOP(Math.round(precio_anual / 12))} al mes` },
  { id: "mensual", nombre: "30 días", precio: precio_mes, nota: "Para un proyecto o una entrega" },
];

const INCLUYE = [`${PLANES.pro.consultas_por_mes} consultas al chat normativo cada mes`, "APU sin cupo mensual, uno por uno o por lotes en Excel", "Todos los proyectos de APU que necesites"];

function Incluye() {
  return (
    <ul className="mt-6 space-y-2.5 text-[15px]">
      {INCLUYE.map((t) => (
        <li key={t} className="flex gap-2.5"><Check size={18} className="mt-0.5 shrink-0 text-navy-200" aria-hidden /> {t}</li>
      ))}
    </ul>
  );
}

export default function ComprarPro() {
  return COBROS_ACTIVOS ? <Compra /> : <EnPausa />;
}

function EnPausa() {
  return (
    <section aria-labelledby="pro" className="rounded-2xl bg-navy-900 p-6 text-white sm:p-8">
      <h2 id="pro" className="text-lg font-semibold">Pro</h2>
      <p className="mt-3 text-3xl font-semibold tracking-tight">Compras en pausa</p>
      <p className="mt-2 text-[15px] leading-relaxed text-navy-100">
        Por ahora no estamos vendiendo Pro. El plan Gratis sigue funcionando igual. Si ya tienes Pro, lo conservas hasta su fecha.
      </p>
      <Incluye />
    </section>
  );
}

function Compra() {
  const router = useRouter();
  const [periodo, setPeriodo] = useState<Periodo>("anual");
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [manual, setManual] = useState(false);
  const elegida = OPCIONES.find((o) => o.id === periodo)!;

  const pagar = async () => {
    setOcupado(true);
    setError(null);
    setManual(false);
    try {
      const { data } = await supabase.auth.getSession();
      if (!data.session) return router.push("/login");
      const r = await crearCobro(periodo, data.session.access_token);
      if (r.tipo === "cobro") return window.location.assign(r.url);
      if (r.tipo === "no_disponible") setManual(true);
      else setError(r.mensaje);
    } catch {
      setError("No se pudo abrir el pago. No se te cobró nada; revisa tu conexión y vuelve a intentarlo.");
    } finally {
      setOcupado(false);
    }
  };

  return (
    <section aria-labelledby="pro" className="rounded-2xl bg-navy-900 p-6 text-white sm:p-8">
      <h2 id="pro" className="text-lg font-semibold">Pro</h2>
      <p className="mt-3 text-5xl font-semibold tracking-tight tabular-nums">{formatCOP(elegida.precio)}</p>
      <p className="mt-1 text-sm text-navy-100">Un solo pago por {elegida.nombre}</p>

      <fieldset disabled={ocupado} className="mt-6 disabled:opacity-70">
        <legend className="mb-2 text-sm text-navy-100">¿Por cuánto tiempo?</legend>
        <div className="grid gap-3 sm:grid-cols-2">
          {OPCIONES.map((o) => (
            <label key={o.id} className={clsx("cursor-pointer rounded-xl border p-4 transition focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-white",
              periodo === o.id ? "border-white bg-white text-navy-900" : "border-navy-500 hover:border-navy-200")}>
              <input type="radio" name="periodo" value={o.id} checked={periodo === o.id} className="sr-only"
                onChange={() => { setPeriodo(o.id); setManual(false); setError(null); }} />
              <span className="flex items-baseline justify-between gap-2 font-semibold"><span>{o.nombre}</span><span className="tabular-nums">{formatCOP(o.precio)}</span></span>
              <span className={clsx("mt-1 block text-sm", periodo === o.id ? "text-navy-700" : "text-navy-100")}>{o.nota}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <Incluye />

      <button type="button" onClick={pagar} disabled={ocupado}
        className="mt-7 flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-bronze-500 px-4 font-semibold text-white transition hover:bg-bronze-600 disabled:opacity-70 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
        {ocupado && <Loader2 size={18} className="animate-spin" aria-hidden />}
        {ocupado ? "Abriendo el pago…" : `Pagar ${formatCOP(elegida.precio)}`}
      </button>
      <p className="mt-3 text-center text-sm text-navy-100">Pagas en la página de Wompi. No se renueva solo.</p>

      {error && <p role="alert" className="mt-4 rounded-xl bg-white px-4 py-3 text-sm text-red-800">{error}</p>}
      {manual && (
        <div role="status" className="mt-4 rounded-xl bg-white px-4 py-4 text-sm leading-relaxed text-concrete-200">
          <p><strong className="text-concrete-50">La activación automática no está disponible ahora.</strong> Puedes pagar con este link de Wompi: escribe allí el correo de tu cuenta de StructAI y activamos Pro a mano al confirmar el pago.</p>
          <a href={LINKS_WOMPI[periodo]} className="mt-3 inline-flex min-h-11 items-center font-semibold text-navy-700 underline underline-offset-2">Pagar {formatCOP(elegida.precio)} con el link</a>
        </div>
      )}
    </section>
  );
}
