import Link from "next/link";
import { LogoSimbolo } from "@/components/Marca";
import ComprarPro from "@/components/ComprarPro";
import { COBROS_ACTIVOS, PLANES } from "@/lib/freemium";

const VENTAS = "mailto:ventas@structai.online";
const g = PLANES.free;

// Solo lo que hoy cambia de verdad entre planes. Cada fila se cumple en apps/api/main.py (LIMITE_*_FREE).
const CUPOS: [string, string][] = [
  ["Consultas al chat normativo", `${g.consultas_por_mes} al mes`],
  ["APU con banda de precios", `${g.apu_por_mes} al mes`],
  ["Proyectos de APU", `${g.proyectos_max}`],
];

export default function PricingPage() {
  return (
    <div className="h-full overflow-y-auto bg-concrete-900">
      <header className="border-b border-concrete-700 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
          <Link href="/" className="flex min-h-11 items-center gap-2">
            <LogoSimbolo size={26} />
            <span className="font-semibold text-navy-900">StructAI</span>
          </Link>
          <Link href="/dashboard" className="flex min-h-11 items-center px-2 text-sm font-medium text-navy-700 hover:text-navy-900">Ir a mi cuenta</Link>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 pb-20 pt-12 sm:pt-16">
        <h1 className="max-w-3xl text-balance font-display text-4xl font-semibold tracking-tight text-navy-900 sm:text-5xl">
          {COBROS_ACTIVOS ? "Calcula gratis. Paga cuando los cupos te queden cortos." : "Calcula gratis."}
        </h1>
        <p className="mt-4 max-w-2xl text-lg leading-relaxed text-concrete-300">
          Los motores de cálculo y la consulta de la NSR-10 por capítulos están abiertos en los dos planes. Pro quita los límites
          de APU y proyectos, y te da 30 veces más consultas al chat.
        </p>

        <div className="mt-10 grid items-start gap-6 lg:grid-cols-[1.25fr_1fr]">
          <ComprarPro />
          <section aria-labelledby="gratis" className="rounded-2xl border border-concrete-700 bg-white p-6 sm:p-8">
            <h2 id="gratis" className="text-lg font-semibold text-navy-900">Gratis</h2>
            <p className="mt-3 text-4xl font-semibold tracking-tight text-navy-900">$0</p>
            <p className="mt-1 text-sm text-concrete-400">Sin tarjeta y sin fecha de vencimiento</p>
            <dl className="mt-6 divide-y divide-concrete-700 border-y border-concrete-700 text-sm">
              {CUPOS.map(([que, cuanto]) => (
                <div key={que} className="flex justify-between gap-4 py-2.5">
                  <dt className="text-concrete-300">{que}</dt>
                  <dd className="font-medium tabular-nums text-concrete-100">{cuanto}</dd>
                </div>
              ))}
              <div className="flex justify-between gap-4 py-2.5">
                <dt className="text-concrete-300">Motores de cálculo y NSR-10</dt>
                <dd className="font-medium text-concrete-100">Incluidos</dd>
              </div>
            </dl>
            <Link href="/login" className="mt-6 flex min-h-11 items-center justify-center rounded-xl border border-navy-300 px-4 text-sm font-semibold text-navy-800 transition hover:border-navy-500">
              Crear cuenta gratis
            </Link>
          </section>
        </div>

        <section aria-labelledby="grupos" className="mt-6 flex flex-col gap-4 rounded-2xl border border-concrete-700 bg-white p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8">
          <div>
            <h2 id="grupos" className="text-lg font-semibold text-navy-900">Universidades y constructoras</h2>
            <p className="mt-1 max-w-xl text-sm leading-relaxed text-concrete-300">
              Estudiantes, docentes y semilleros de ingeniería civil pueden pedir acceso educativo sin costo. Para una empresa, armamos la cotización contigo.
            </p>
          </div>
          <a href={`${VENTAS}?subject=StructAI%20para%20mi%20organizaci%C3%B3n`} className="flex min-h-11 shrink-0 items-center justify-center rounded-xl border border-navy-300 px-5 text-sm font-semibold text-navy-800 transition hover:border-navy-500">
            Escribir a ventas
          </a>
        </section>

        {COBROS_ACTIVOS && <section aria-labelledby="dudas" className="mt-14 max-w-3xl">
          <h2 id="dudas" className="text-2xl font-semibold tracking-tight text-navy-900">Antes de pagar</h2>
          <dl className="mt-5 space-y-6 text-[15px] leading-relaxed">
            {([
              ["¿Se renueva solo?", "No. Es un pago por 30 o por 365 días. Al terminar vuelves a Gratis, con tus cálculos guardados, y decides si pagas otra vez."],
              ["¿Y si pago antes de que se me acabe?", "Los días nuevos se suman a los que te quedan."],
              ["¿Quién recibe los datos de mi tarjeta?", "Wompi, de Bancolombia. Pagas en su página y StructAI nunca ve esos datos."],
              ["¿Puedo arrepentirme?", <>Sí, en los términos de ley. Están explicados en los <Link href="/terminos" className="font-medium text-navy-700 underline underline-offset-2">términos de uso</Link>.</>],
            ] as const).map(([p, r]) => (
              <div key={p}>
                <dt className="font-semibold text-concrete-50">{p}</dt>
                <dd className="mt-1 text-concrete-300">{r}</dd>
              </div>
            ))}
          </dl>
        </section>}
      </main>
    </div>
  );
}
