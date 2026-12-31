import Image from "next/image";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import catalogo from "@/data/motores.json";
import hipotesis from "@/data/hipotesis.json";

// Secciones de la portada larga (#210, F1). Ninguna cifra se escribe a mano: el catálogo sale de
// scripts/inventario/catalogo_motores.py y las hipótesis de scripts/inventario/hipotesis_web.py, y el CI falla si
// cualquiera de los dos JSON no corresponde al repo. Así la portada no se atrasa cuando se agrega un motor o se cierra
// una hipótesis.

const REPO = "https://github.com/wilmerjoseperezorozco-dev/structai";

type Motor = (typeof catalogo.motores)[number];

const MOTORES = catalogo.motores as Motor[];
const CON_API = MOTORES.filter((m) => m.estado === "con endpoint");
const PRUEBAS = MOTORES.reduce((s, m) => s + m.pruebas, 0);
const fmtEntero = (n: number) => n.toLocaleString("es-CO");

// Contenedor común: mismo ancho y respiro vertical en todas las secciones; la separación la da el borde superior.
function Seccion({ id, titulo, children, entrada }: { id: string; titulo: string; entrada?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="border-t border-concrete-800">
      <div className="mx-auto max-w-6xl px-5 py-16 sm:py-20">
        <div className="max-w-2xl">
          <h2 id={id} className="font-display text-3xl font-semibold tracking-tight text-navy-900 sm:text-4xl">
            {titulo}
          </h2>
          {entrada && <div className="mt-4 text-base leading-relaxed text-concrete-300">{entrada}</div>}
        </div>
        <div className="mt-10">{children}</div>
      </div>
    </section>
  );
}

// ── El diseñador ────────────────────────────────────────────────────────────────────────────────────────────────
// Capturas de /edificio con la plantilla de Barranquilla, calculada por el motor. Si cambia la pantalla, hay que repetirlas.
export function SeccionDisenador() {
  return (
    <Seccion
      id="titulo-disenador"
      titulo="Tu edificio, diseñado y en papel"
      entrada="Escribe luces, pisos y secciones. El motor busca el refuerzo de cada viga y columna, pinta las piezas más exigidas y deja lista la memoria con los numerales de la NSR-10. Prueba otra sección y compara concreto, acero y CO₂."
    >
      <div className="grid gap-8 lg:grid-cols-[2.05fr_1fr] lg:items-start">
        <figure className="min-w-0">
          <Image src="/portada/disenador.webp" width={2040} height={1350} sizes="(min-width: 1152px) 740px, 100vw"
            alt="Pantalla del diseñador: a la izquierda los datos de un edificio de 5 pisos en Barranquilla; a la derecha las cantidades y el pórtico en 3D, coloreado según la flexión que usa cada pieza"
            className="h-auto w-full rounded-2xl border border-concrete-700" />
          <figcaption className="mt-3 text-sm text-concrete-400">Mientras más oscura la pieza, más cerca está de su resistencia.</figcaption>
        </figure>
        <figure className="mx-auto w-full max-w-xs min-w-0 lg:max-w-none">
          <Image src="/portada/memoria.webp" width={1224} height={1584} sizes="(min-width: 1024px) 360px, 320px"
            alt="Primera página de la memoria de cálculo: vista del edificio, resultado, cantidades y datos de entrada con su numeral"
            className="h-auto w-full border border-concrete-700" />
          <figcaption className="mt-3 text-sm text-concrete-400">La memoria también lista lo que el motor no verifica.</figcaption>
        </figure>
      </div>
      <Link href="/edificio"
        className="mt-8 inline-flex min-h-11 items-center gap-2 rounded-xl bg-navy-900 px-5 text-sm font-semibold text-white transition hover:bg-navy-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500">
        Diseñar mi edificio
      </Link>
    </Seccion>
  );
}

// ── El método: RVI + DVT ────────────────────────────────────────────────────────────────────────────────────────
export function SeccionMetodo() {
  return (
    <Seccion
      id="titulo-metodo"
      titulo="RVI + DVT: por qué puedes revisar cada resultado"
      entrada="El asistente busca en las normas indexadas y cita la fuente. Si la pregunta es un cálculo que cubre un motor, la cuenta la hace el motor, y se abstiene cuando el caso cae fuera de lo que sabe resolver."
    >
      <dl className="grid gap-8 md:grid-cols-2">
        <div className="border-l-2 border-navy-200 pl-5">
          <dt className="font-display text-xl font-semibold text-navy-900">Razonamiento Verificable de Ingeniería</dt>
          <dd className="mt-2 text-base leading-relaxed text-concrete-300">En cada cálculo de un motor: la ecuación, las unidades y los supuestos a la vista, o una abstención.</dd>
        </div>
        <div className="border-l-2 border-[#B4530C] pl-5">
          <dt className="font-display text-xl font-semibold text-navy-900">Descubrimiento Verificable del Territorio</dt>
          <dd className="mt-2 text-base leading-relaxed text-concrete-300">Hipótesis sobre suelo, agua y riesgo, registradas antes de medirlas. Solo entran al producto cuando los datos las sostienen.</dd>
        </div>
      </dl>
      <p className="mt-10 font-display text-2xl text-navy-700">El lenguaje propone, la ecuación verifica, el ingeniero firma.</p>
    </Seccion>
  );
}

// ── De la entrada a la comprobación ─────────────────────────────────────────────────────────────────────────────
// Los nombres de campo son los del esquema real (ResultadoVigaConcreto en docs/api/openapi.json), no una ilustración.
const PASOS = [
  {
    titulo: "Entrada con rangos",
    texto:
      "Cada campo tiene unidad y rango en el esquema. Un campo que el motor no conoce se rechaza en lugar de ignorarse en silencio.",
  },
  {
    titulo: "Cálculo determinista",
    texto:
      "La cuenta la hace código Python con pruebas, no el modelo de lenguaje. La misma entrada da siempre la misma salida.",
  },
  {
    titulo: "Salida tipada o abstención",
    texto:
      "Si el caso está dentro del dominio, la respuesta trae los campos de abajo. Si falta una condición de la norma, responde 422 y dice cuál.",
  },
];

const CAMPOS = [
  ["valor", "El resultado, con la demanda y la capacidad de cada comprobación."],
  ["unidad_si", "La unidad del resultado, siempre del Sistema Internacional."],
  ["ecuacion", "La ecuación que se usó, escrita como en la norma."],
  ["referencia_normativa", "El numeral exacto, por ejemplo C.10.2 o C.11.4.7.2."],
  ["supuestos", "Lo que el motor dio por hecho para poder calcular."],
  ["en_borde_dominio", "Verdadero si la entrada está cerca del límite de validez del método."],
] as const;

export function SeccionComprobacion() {
  return (
    <Seccion
      id="titulo-comprobacion"
      titulo="De la entrada a la comprobación"
      entrada="Lo que hay detrás de cada cálculo de un motor, en tres pasos. Es la misma ruta para la viga que puedes calcular justo abajo y para los demás motores con API."
    >
      <div className="grid gap-10 lg:grid-cols-[1fr_1.1fr]">
        <ol className="space-y-6">
          {PASOS.map((p, i) => (
            <li key={p.titulo} className="flex gap-4">
              <span
                aria-hidden="true"
                className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full border border-navy-300 font-display text-sm text-navy-700"
              >
                {i + 1}
              </span>
              <div>
                <p className="font-semibold text-concrete-50">{p.titulo}</p>
                <p className="mt-1 text-sm leading-relaxed text-concrete-400">{p.texto}</p>
              </div>
            </li>
          ))}
        </ol>

        <div className="rounded-2xl border border-concrete-800 bg-concrete-900">
          <p className="border-b border-concrete-800 px-5 py-3 text-sm font-medium text-concrete-200">
            Campos de la respuesta de <code className="font-mono text-[13px] text-navy-700">/v1/concreto/viga</code>
          </p>
          <dl className="divide-y divide-concrete-800">
            {CAMPOS.map(([campo, texto]) => (
              <div key={campo} className="grid gap-1 px-5 py-3 sm:grid-cols-[13rem_1fr] sm:gap-4">
                <dt className="font-mono text-[13px] text-concrete-100">{campo}</dt>
                <dd className="text-sm text-concrete-400">{texto}</dd>
              </div>
            ))}
            <div className="grid gap-1 px-5 py-3 sm:grid-cols-[13rem_1fr] sm:gap-4">
              <dt className="font-mono text-[13px] text-[#B4530C]">HTTP 422</dt>
              <dd className="text-sm text-concrete-400">
                La abstención: el motor no calcula y explica qué condición falta. Puedes verla en el ejemplo de la API,
                con f&apos;c 17,5 MPa en DMO.
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </Seccion>
  );
}

// ── Qué se puede calcular ───────────────────────────────────────────────────────────────────────────────────────
// Filas generadas del catálogo: nombre, qué calcula, normas, pruebas y el primer límite declarado. Un motor nuevo
// aparece aquí en cuanto se regenera el catálogo, sin tocar este archivo.
export function SeccionCatalogo() {
  const sinApi = MOTORES.length - CON_API.length;
  return (
    <Seccion
      id="titulo-catalogo"
      titulo="Qué se puede calcular"
      entrada={
        <>
          {CON_API.length} motores responden por API hoy
          {sinApi > 0 ? ` y ${sinApi} están en el repositorio sin ruta pública activa` : ""}. Entre todos suman{" "}
          {fmtEntero(PRUEBAS)} pruebas automáticas. Cada fila dice qué calcula, con qué norma y hasta dónde llega.
        </>
      }
    >
      <ul className="divide-y divide-concrete-800 border-y border-concrete-800">
        {CON_API.map((m) => (
          <li key={m.paquete} className="grid gap-2 py-5 md:grid-cols-[14rem_1fr_11rem] md:gap-6">
            <div>
              <p className="font-semibold text-concrete-50">{m.nombre}</p>
              <p className="mt-0.5 text-xs text-concrete-500">{m.normas.join(" · ")}</p>
            </div>
            <div className="text-sm leading-relaxed text-concrete-300">
              <p>{m.que_calcula}</p>
              {m.limites.length > 0 && (
                <p className="mt-2 text-concrete-500">
                  <span className="font-medium text-concrete-400">Límite: </span>
                  {m.limites[0]}
                </p>
              )}
            </div>
            <p className="text-sm tabular-nums text-concrete-400 md:text-right">
              {fmtEntero(m.pruebas)} pruebas
            </p>
          </li>
        ))}
      </ul>
      <p className="mt-5 text-sm text-concrete-400">
        <Link
          href="/motores"
          className="text-navy-700 underline underline-offset-4 hover:text-navy-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-500"
        >
          Ver el catálogo completo
        </Link>
        , con los motores que aún no tienen ruta pública activa y todos sus límites.
      </p>
    </Seccion>
  );
}

// ── DVT: hipótesis registradas ──────────────────────────────────────────────────────────────────────────────────
export const VEREDICTO: Record<string, string> = {
  CONFIRMADA: "Confirmada",
  NO_CONFIRMADA: "No confirmada",
  EN_CONTRA: "En contra",
  DESCRIPTIVA: "Descriptiva",
  NO_CONCLUYENTE: "No concluyente",
  VALIDACION: "Validación",
  NO_EVALUABLE: "No evaluable",
  EXPLORATORIA: "Exploratoria",
};

export function SeccionHipotesis() {
  return (
    <Seccion
      id="titulo-hipotesis"
      titulo="Registro de hipótesis e investigaciones"
      entrada={
        <>
          Para cambiar un método, la pregunta y el criterio para aceptarla se escriben antes de la prueba que decide. Hay{" "}
          {hipotesis.total} en el registro: {hipotesis.confirmadas} se confirmaron, {hipotesis.adversas} no, o salieron en
          contra, y {hipotesis.por_veredicto.EXPLORATORIA + hipotesis.por_veredicto.DESCRIPTIVA} son exploratorias o
          descriptivas. Las que fallan se publican igual, porque también dicen qué no hay que construir.
        </>
      }
    >
      <ul className="divide-y divide-concrete-800 border-y border-concrete-800">
        {hipotesis.ultimas.map((h) => (
          <li key={h.id} className="grid gap-2 py-4 sm:grid-cols-[9rem_1fr] sm:gap-6">
            <p
              className={
                h.adversa
                  ? "text-sm font-semibold text-[#B4530C]"
                  : "text-sm font-semibold text-navy-700"
              }
            >
              {VEREDICTO[h.veredicto] ?? h.veredicto}
            </p>
            <p className="text-sm leading-relaxed text-concrete-300">
              {h.titulo}
              {h.issue && (
                <>
                  {" "}
                  <a
                    href={h.issue}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="whitespace-nowrap text-concrete-500 underline underline-offset-4 hover:text-navy-700"
                  >
                    ver el issue
                  </a>
                </>
              )}
            </p>
          </li>
        ))}
      </ul>
      <p className="mt-5 text-sm text-concrete-500">
        Las últimas {hipotesis.ultimas.length} del registro, actualizado el {hipotesis.actualizado}.{" "}
        <a
          href={`${REPO}/blob/master/docs/hipotesis/registro_hipotesis.json`}
          target="_blank"
          rel="noopener noreferrer"
          className="text-navy-700 underline underline-offset-4 hover:text-navy-900"
        >
          Leer el registro completo
        </a>
      </p>
    </Seccion>
  );
}

// ── Reproducir y citar, y cierre ────────────────────────────────────────────────────────────────────────────────
const RECURSOS = [
  {
    titulo: "Código abierto",
    texto: "Los motores, sus pruebas y esta página están en GitHub. Cualquier cifra se puede rastrear hasta su archivo.",
    href: REPO,
    enlace: "Abrir el repositorio",
  },
  {
    titulo: "Registro científico",
    texto: "Cada versión queda archivada en Zenodo con un DOI que se puede citar en un informe o una tesis.",
    href: "https://doi.org/10.5281/zenodo.21851529",
    enlace: "DOI 10.5281/zenodo.21851529",
  },
  {
    titulo: "Contrato de la API",
    texto: "El esquema OpenAPI versionado describe cada entrada, unidad y respuesta de los motores.",
    href: `${REPO}/blob/master/docs/api/openapi.json`,
    enlace: "Ver el esquema",
  },
];

export function SeccionReproducir() {
  return (
    <Seccion
      id="titulo-reproducir"
      titulo="Reproducir y citar"
      entrada="Nada de lo anterior hay que creérselo: se puede comprobar."
    >
      <div className="grid gap-8 md:grid-cols-3">
        {RECURSOS.map((r) => (
          <div key={r.titulo} className="border-l-2 border-navy-200 pl-4">
            <p className="font-semibold text-concrete-50">{r.titulo}</p>
            <p className="mt-1 text-sm leading-relaxed text-concrete-400">{r.texto}</p>
            <a
              href={r.href}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 inline-block text-sm text-navy-700 underline underline-offset-4 hover:text-navy-900"
            >
              {r.enlace}
            </a>
          </div>
        ))}
      </div>
    </Seccion>
  );
}

export function SeccionCierre() {
  return (
    <section aria-labelledby="titulo-cierre" className="bg-navy-900">
      <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-5 py-16 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 id="titulo-cierre" className="font-display text-3xl font-semibold tracking-tight text-white">
            Pregunta, calcula y revisa la fuente.
          </h2>
          <p className="mt-2 max-w-xl text-sm text-navy-100">
            Empiezas sin pagar y sin tarjeta. La firma sigue siendo del ingeniero responsable.
          </p>
        </div>
        <Link
          href="/login"
          className="inline-flex items-center gap-2 rounded-xl bg-bronze-500 px-5 py-3 text-sm font-semibold text-white transition hover:bg-bronze-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
        >
          Empezar gratis
          <ArrowRight size={16} aria-hidden="true" />
        </Link>
      </div>
    </section>
  );
}
