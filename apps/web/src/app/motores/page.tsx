import Link from "next/link";
import { ArrowLeft, CheckCircle2, CircleDashed, PowerOff, Server } from "lucide-react";
import catalogo from "@/data/motores.json";

// Las tarjetas salen de apps/web/src/data/motores.json, que genera scripts/inventario/catalogo_motores.py desde
// docs/motores.json y el código (#359). Mismo estado que el README: aquí no se escribe nada a mano.

export const metadata = {
  title: "Motores de cálculo — StructAI",
  description:
    "Qué calcula cada motor de StructAI, con qué norma, cuántas pruebas tiene, si su despliegue está verificado y qué límites conocidos tiene.",
  alternates: { canonical: "/motores" },
};

type Motor = (typeof catalogo.motores)[number];

function Estado({ m }: { m: Motor }) {
  if (m.estado === "apagado en producción")
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-ink-400">
        <PowerOff size={12} /> Apagado en producción
      </span>
    );
  if (m.estado === "sin endpoint")
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-ink-400">
        <CircleDashed size={12} /> Sin endpoint todavía
      </span>
    );
  if (m.despliegue_verificado)
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-emerald-800">
        <CheckCircle2 size={12} /> Despliegue verificado con una llamada real
      </span>
    );
  return (
    <span className="inline-flex items-center gap-1 text-[11px] text-bronze-300">
      <Server size={12} /> Con endpoint; despliegue sin verificar
    </span>
  );
}

export default function MotoresPage() {
  const motores = catalogo.motores;
  const verificados = motores.filter((m) => m.despliegue_verificado).length;
  return (
    <div className="h-full overflow-y-auto bg-ink-950 px-4 py-10">
      <div className="mx-auto max-w-4xl">
        <Link
          href="/"
          className="mb-6 inline-flex items-center gap-1.5 text-xs text-ink-400 transition hover:text-bronze-300"
        >
          <ArrowLeft size={14} />
          Inicio
        </Link>
        <h1 className="mb-2 font-display text-4xl font-semibold tracking-tight text-navy-900">Motores de cálculo</h1>
        <p className="mb-2 max-w-2xl text-sm leading-relaxed text-ink-300">
          Cada motor es código que calcula, no un modelo de lenguaje que redacta. Esta página sale del catálogo del
          repositorio y se regenera con él. Los límites conocidos van en cada tarjeta, porque saber dónde no sirve un
          cálculo importa tanto como saber qué calcula.
        </p>
        <p className="mb-8 text-xs text-ink-500">
          {motores.length} motores · {verificados} con despliegue verificado con una llamada real · Resultados de apoyo
          al diseño: orientan y no autorizan; la responsabilidad del diseño es del ingeniero (Ley 400 de 1997).
        </p>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {motores.map((m) => (
            <article key={m.paquete} className="flex min-w-0 flex-col break-words rounded-2xl border border-ink-800 bg-ink-900/60 p-5">
              <h2 className="text-base font-semibold text-concrete-50">{m.nombre}</h2>
              <div className="mb-3 mt-1">
                <Estado m={m} />
              </div>
              <p className="mb-3 text-sm leading-relaxed text-ink-300">{m.que_calcula}</p>
              <p className="mb-3 text-xs text-ink-400">
                <span className="text-ink-500">Normas y métodos: </span>
                {m.normas.join("; ")}
              </p>
              <dl className="mb-3 grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg bg-ink-950/60 px-2 py-1.5">
                  <dt className="text-[10px] text-ink-500">Endpoints</dt>
                  <dd className="text-sm text-ink-100">{m.endpoints}</dd>
                </div>
                <div className="rounded-lg bg-ink-950/60 px-2 py-1.5">
                  <dt className="text-[10px] text-ink-500">Pruebas</dt>
                  <dd className="text-sm text-ink-100">{m.pruebas}</dd>
                </div>
                <div className="rounded-lg bg-ink-950/60 px-2 py-1.5">
                  <dt className="text-[10px] text-ink-500">Contrato</dt>
                  <dd className="text-sm text-ink-100">{m.contrato_uniforme ? "sí" : "no"}</dd>
                </div>
              </dl>
              <div className="mt-auto">
                <h3 className="mb-1 text-[11px] font-medium uppercase tracking-wide text-ink-500">Límites conocidos</h3>
                {m.limites.length ? (
                  <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-ink-400">
                    {m.limites.map((l) => (
                      <li key={l}>{l}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-ink-500">
                    Ninguno documentado todavía. Que no haya límites escritos no significa que no existan.
                  </p>
                )}
              </div>
            </article>
          ))}
        </div>

        <p className="mt-8 text-xs text-ink-500">
          «Contrato» indica si el motor entrega cada resultado con unidad, ecuación, referencia normativa, supuestos y
          aviso de responsabilidad. Las pruebas son funciones de prueba del paquete. La ficha completa de cada motor
          está en su README del{" "}
          <a
            href="https://github.com/wilmerjoseperezorozco-dev/structai"
            target="_blank"
            rel="noopener noreferrer"
            className="text-bronze-300 hover:underline"
          >
            repositorio
          </a>
          .
        </p>
      </div>
    </div>
  );
}
