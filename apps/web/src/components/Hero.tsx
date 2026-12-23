import Link from "next/link";
import { ArrowRight, BadgeCheck } from "lucide-react";
import Image from "next/image";
import { Marca, EnlacesProyecto } from "@/components/Marca";
import { CodigoApi } from "@/components/CodigoApi";
import { CalculadoraViga } from "@/components/CalculadoraViga";
import { OBRAS } from "@/lib/obras";
import { Edificio3D } from "@/components/portada/Edificio3D";
import {
  SeccionCatalogo,
  SeccionCierre,
  SeccionComprobacion,
  SeccionDisenador,
  SeccionHipotesis,
  SeccionReproducir,
} from "@/components/portada/Secciones";

export function Hero() {
  return (
    <div className="h-full overflow-y-auto bg-ink-950">
      <div>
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

          {/* Hero: RVI + DVT a la izquierda, a la derecha, un edificio diseñado por el motor, en 3D */}
          <div className="grid items-start gap-10 px-5 pb-12 pt-8 sm:pt-14 lg:grid-cols-[1fr_1.35fr] lg:gap-12">
            <div className="min-w-0">
              <h1 className="font-display text-[3.4rem] font-semibold leading-none tracking-tight text-navy-900 sm:text-7xl">
                RVI <span className="text-[#B4530C]" aria-hidden="true">+</span><span className="sr-only">y</span> DVT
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

            <Edificio3D />
          </div>
        </div>
      </div>

      {/* Contexto: obra colombiana real, con autor y licencia visibles (CC BY-SA exige el crédito) */}
      <figure className="relative mx-auto max-w-6xl px-5 pb-4">
        <p className="mb-4 max-w-2xl text-base leading-relaxed text-concrete-300">
          Hecho para la obra colombiana: la NSR-10, la Resolución 0330 de 2017 para acueducto y alcantarillado, los
          manuales del INVIAS y precios de insumos de Barranquilla. Cada motor dice qué norma aplica y en qué numeral.
        </p>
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

      <SeccionDisenador />

      <section aria-labelledby="titulo-python" className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-16 sm:py-20 lg:grid-cols-[1fr_1.35fr] lg:gap-12">
        <div>
          <h2 id="titulo-python" className="font-display text-3xl font-semibold tracking-tight text-navy-900 sm:text-4xl">
            El mismo cálculo, desde tu programa
          </h2>
          <p className="mt-4 text-base leading-relaxed text-concrete-300">
            Los motores responden por una API. Aquí, una viga: cambia el caso y mira cómo el motor la calcula o se niega
            y dice por qué.
          </p>
        </div>
        <CodigoApi />
      </section>

      <SeccionComprobacion />

      <CalculadoraViga />

      <SeccionCatalogo />
      <SeccionHipotesis />
      <SeccionReproducir />
      <SeccionCierre />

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
