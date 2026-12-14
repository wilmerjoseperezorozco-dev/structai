"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Calculator,
  Ruler,
  Droplets,
  Mountain,
  Route,
  ClipboardList,
  ArrowRight,
  Plus,
  BadgeCheck,
} from "lucide-react";
import clsx from "clsx";
import Image from "next/image";
import { Marca, EnlacesProyecto } from "@/components/Marca";
import { CodigoApi } from "@/components/CodigoApi";
import { CalculadoraViga } from "@/components/CalculadoraViga";
import { OBRAS } from "@/lib/obras";
import catalogo from "@/data/motores.json";

type Motor = {
  nombre: string;
  dominio: string;
  // Guía corta que aparece al pasar el mouse o tocar la tarjeta — capacidad
  // real del motor, no marketing genérico (ver [[project_construdata]] en
  // la memoria del proyecto: cada uno de estos ya tiene tests reales).
  guia: string;
  icon: React.ReactNode;
};

const MOTORES: Motor[] = [
  {
    nombre: "APU",
    dominio: "Precios unitarios",
    guia: "Análisis de precios unitarios con su dispersión: percentiles 5 y 95 de una simulación Monte Carlo sobre los precios de los insumos, catálogo Construdata 2026 Barranquilla, cada insumo trazado a su fuente.",
    icon: <Calculator size={17} />,
  },
  {
    nombre: "Estructural",
    dominio: "Deformación y pandeo",
    guia: "Deformación de vigas (Euler-Bernoulli) y pandeo de columnas (Euler/Johnson), con simulación Monte Carlo de incertidumbre sobre los resultados.",
    icon: <Ruler size={17} />,
  },
  {
    nombre: "AquAI",
    dominio: "Acueducto y alcantarillado",
    guia: "Acueducto y alcantarillado bajo la Res. 0330 de 2017 (que reemplazó al RAS 2000): cadena de caudales, Hazen-Williams, golpe de ariete, diseño de PTAP/PTAR y tarifas CRA.",
    icon: <Droplets size={17} />,
  },
  {
    nombre: "GeoPot",
    dominio: "Geotecnia y laboratorio",
    guia: "Laboratorio de suelos (clasificación USCS, Proctor, CBR) y zonificación sísmica NSR-10 por municipio (Apéndice A-4), con norma ASTM/INV citada en cada resultado.",
    icon: <Mountain size={17} />,
  },
  {
    nombre: "Vías",
    dominio: "Diseño vial INVIAS",
    guia: "Diseño geométrico y de pavimentos (INVIAS 2008, AASHTO-93), más verificadores de materiales según NTC (agregados, mampostería, aditivos y escorias).",
    icon: <Route size={17} />,
  },
  {
    nombre: "Gerencia",
    dominio: "Valor ganado y alertas",
    guia: "Valor ganado (CPI, SPI, EAC), fecha de término proyectada con el SPI y alertas de riesgo por tendencia del avance, sobre los datos reales de tu obra.",
    icon: <ClipboardList size={17} />,
  },
];

export function Hero() {
  // Sin "hover-only": esta es una PWA que se usa mucho desde el celular,
  // donde no existe :hover real. El mismo estado se activa con mouse
  // (desktop), con tap (móvil, vía onClick) y con teclado (foco natural de
  // <button>) — nunca queda información solo detrás de un mouseover.
  const [abierto, setAbierto] = useState<string | null>(null);

  return (
    <div className="h-full overflow-y-auto bg-ink-950">
      <div className="relative overflow-hidden">
        {/* Atmósfera: retícula de plano técnico + resplandor cálido, muy sutil */}
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-[0.06]"
          style={{
            backgroundImage:
              "linear-gradient(#E6B564 1px, transparent 1px), linear-gradient(90deg, #E6B564 1px, transparent 1px)",
            backgroundSize: "42px 42px",
          }}
        />
        <div
          aria-hidden
          className="pointer-events-none absolute -top-24 left-1/2 h-[28rem] w-[28rem] -translate-x-1/2 rounded-full bg-bronze-700/20 blur-[110px]"
        />

        <div className="relative mx-auto max-w-6xl">
          {/* Barra superior */}
          <header className="flex items-center justify-between px-5 py-4">
            <Marca size={32} />
            <div className="flex items-center gap-2 sm:gap-3">
              <EnlacesProyecto />
              <Link
                href="/login"
                className="rounded-lg bg-navy-700 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-navy-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500"
              >
                Ingresar
              </Link>
            </div>
          </header>

          {/* Hero: RVI + DVT a la izquierda, una viga calculada desde Python a la derecha */}
          <div className="grid items-start gap-10 px-5 pb-12 pt-8 sm:pt-14 lg:grid-cols-[1fr_1.05fr] lg:gap-12">
            <div>
              <h1 className="font-display text-[3.4rem] font-semibold leading-none tracking-tight text-navy-900 sm:text-7xl">
                RVI <span className="text-[#C25A12]" aria-hidden="true">+</span><span className="sr-only">y</span> DVT
              </h1>

              <dl className="mt-6 space-y-3 border-l-2 border-navy-200 pl-4">
                <div>
                  <dt className="text-sm font-semibold text-concrete-50">Razonamiento Verificable de Ingeniería</dt>
                  <dd className="text-sm text-concrete-400">En cada cálculo de un motor: la ecuación, las unidades y los supuestos a la vista, o una abstención.</dd>
                </div>
                <div>
                  <dt className="text-sm font-semibold text-concrete-50">Descubrimiento Verificable del Territorio</dt>
                  <dd className="text-sm text-concrete-400">Hipótesis sobre suelo, agua y riesgo, registradas antes de medirlas.</dd>
                </div>
              </dl>

              <p className="mt-6 max-w-xl text-base leading-relaxed text-concrete-300">
                Preguntas en lenguaje natural. El asistente busca en las normas indexadas y cita la fuente; cuando la
                pregunta es un cálculo que cubre uno de los motores, el motor determinista hace la cuenta, deja a la
                vista la ecuación, las unidades y los supuestos, y se niega a responder si el caso cae fuera de lo que
                sabe resolver. Lo que todavía no está demostrado queda escrito como hipótesis antes de tocar los datos, y
                solo entra al producto cuando los datos lo sostienen.
              </p>

              <p className="mt-5 font-display text-lg text-navy-700">
                El lenguaje propone, la ecuación verifica, el ingeniero firma.
              </p>

              {/* Un solo botón principal por pantalla; lo demás es secundario */}
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link
                  href="/login"
                  className="inline-flex items-center gap-2 rounded-xl bg-bronze-500 px-5 py-3 text-sm font-semibold text-white transition hover:bg-bronze-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500"
                >
                  Empezar gratis
                  <ArrowRight size={16} aria-hidden="true" />
                </Link>
                <Link
                  href="/pricing"
                  className="inline-flex items-center gap-2 rounded-xl border border-concrete-700 bg-concrete-800 px-5 py-3 text-sm text-concrete-200 transition hover:border-navy-300 hover:text-navy-700"
                >
                  Ver planes
                </Link>
                <Link
                  href="/comparacion"
                  className="-mx-2 -my-1.5 inline-flex items-center gap-1 px-2 py-1.5 text-sm text-concrete-400 transition hover:text-navy-700"
                >
                  ¿Por qué StructAI?
                </Link>
              </div>
            </div>

            <CodigoApi />
          </div>
        </div>
      </div>

      {/* Obra: foto real, con autor y licencia visibles (CC BY-SA exige el crédito) */}
      <figure className="relative mx-auto max-w-6xl px-5">
        <div className="relative aspect-[21/9] overflow-hidden rounded-2xl">
          <Image
            src={OBRAS.pumarejoAereo.archivo}
            alt={OBRAS.pumarejoAereo.alt}
            fill
            sizes="(min-width: 1152px) 1112px, 100vw"
            className="object-cover"
            priority={false}
          />
        </div>
        <figcaption className="mt-2 text-[11px] text-concrete-500">
          {OBRAS.pumarejoAereo.obra}, {OBRAS.pumarejoAereo.lugar}. Foto de {OBRAS.pumarejoAereo.autor},{" "}
          <a href={OBRAS.pumarejoAereo.licenciaUrl} target="_blank" rel="noopener noreferrer" className="underline hover:text-navy-700">
            {OBRAS.pumarejoAereo.licencia}
          </a>
          , vía{" "}
          <a href={OBRAS.pumarejoAereo.fuente} target="_blank" rel="noopener noreferrer" className="underline hover:text-navy-700">
            Wikimedia Commons
          </a>
          ; reducida de tamaño.
        </figcaption>
      </figure>

      <CalculadoraViga />

      {/* Motores */}
      <div className="mx-auto max-w-6xl px-5 py-10">
        <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
          <p className="text-sm font-medium text-concrete-300">
            {MOTORES.length} de los {catalogo.motores.length} motores del catálogo
          </p>
          <Link href="/motores" className="text-sm text-navy-700 underline-offset-4 transition hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500">
            Ver el catálogo completo, con el alcance de cada uno
          </Link>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {MOTORES.map((m) => {
            const activo = abierto === m.nombre;
            return (
              <button
                key={m.nombre}
                type="button"
                aria-expanded={activo}
                // Bug real encontrado probando en emulación táctil real
                // (celular): con onMouseEnter/onMouseLeave, un tap en
                // touch dispara un mouseenter+click sintéticos y LUEGO un
                // mouseleave sintético -- el mouseleave pisaba el estado
                // que el click acababa de fijar, así que la tarjeta se
                // abría y se cerraba sola en el mismo tap. El click ahora
                // es la ÚNICA fuente de verdad del estado (funciona igual
                // con tap, teclado o mouse) -- el hover de mouse real es
                // 100% CSS (`group-hover:` abajo), nunca toca este estado.
                onClick={() => setAbierto(activo ? null : m.nombre)}
                className={clsx(
                  "group flex w-full flex-col items-start gap-2.5 rounded-xl border px-3.5 py-3 text-left transition-all duration-300",
                  activo
                    ? "border-bronze-600/60 bg-ink-900 shadow-[0_0_28px_-10px_rgba(217,154,63,0.4)]"
                    : "border-ink-800 bg-ink-900/50 hover:border-bronze-700/40 hover:bg-ink-900"
                )}
              >
                <div className="flex w-full items-start gap-2.5">
                  <span
                    className={clsx(
                      "mt-0.5 rounded-md p-1 transition-colors duration-300 group-hover:bg-bronze-500/15 group-hover:text-bronze-300",
                      activo ? "bg-bronze-500/15 text-bronze-300" : "text-bronze-400"
                    )}
                  >
                    {m.icon}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-ink-100">{m.nombre}</p>
                    <p className="truncate text-xs text-ink-500">{m.dominio}</p>
                  </div>
                  <Plus
                    size={13}
                    className={clsx(
                      "mt-1 flex-shrink-0 text-ink-600 transition-transform duration-300",
                      activo && "rotate-45 text-bronze-400"
                    )}
                  />
                </div>

                {/* Guía — dos disparadores independientes que nunca se
                    pisan entre sí: `activo` (click, el estado real/ARIA,
                    funciona con tap y teclado) via una clase forzada, y
                    hover de mouse real (`group-hover:`, puramente CSS, un
                    tap nunca lo activa) como vista previa ambiental sin
                    tocar el estado. Técnica grid-template-rows 0fr->1fr
                    para animar a "altura automática" sin medir con JS. */}
                <div
                  className={clsx(
                    "grid w-full grid-rows-[0fr] transition-[grid-template-rows] duration-300 ease-out group-hover:grid-rows-[1fr]",
                    activo && "!grid-rows-[1fr]"
                  )}
                >
                  <div className="overflow-hidden">
                    <p className="pt-2 text-xs leading-relaxed text-ink-400">
                      {m.guia}
                    </p>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Pie — el DOI es real, no un adorno: registrado en Zenodo, listado
          en CITATION.cff/README.md del repo, verificado en vivo que
          resuelve (doi.org -> Zenodo) antes de ponerlo aquí. Es un DOI
          "concepto" (10.5281/zenodo.21851529) -- Zenodo lo mantiene
          apuntando siempre a la última versión archivada. */}
      <div className="mx-auto max-w-6xl px-5 pb-8 pt-2">
        <nav aria-label="Información" className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-ink-500">
          <Link href="/motores" className="transition hover:text-bronze-300">Motores</Link>
          <Link href="/changelog" className="transition hover:text-bronze-300">Historial de cambios</Link>
          <Link href="/seguridad" className="transition hover:text-bronze-300">Seguridad</Link>
          <Link href="/terminos" className="transition hover:text-bronze-300">Términos</Link>
          <Link href="/privacidad" className="transition hover:text-bronze-300">Privacidad</Link>
        </nav>
        <a
          href="https://doi.org/10.5281/zenodo.21851529"
          target="_blank"
          rel="noopener noreferrer"
          className="-mx-2 -my-2 mt-2 inline-flex items-center gap-1.5 px-2 py-2 font-mono text-[10px] text-ink-500 transition hover:text-bronze-300"
        >
          <BadgeCheck size={11} className="flex-shrink-0 text-bronze-500" />
          DOI 10.5281/zenodo.21851529
        </a>
      </div>
    </div>
  );
}
