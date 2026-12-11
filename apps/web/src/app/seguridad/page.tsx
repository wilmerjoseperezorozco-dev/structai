import Link from "next/link";
import { ArrowLeft, ShieldCheck } from "lucide-react";

// Resumen público de SECURITY.md (#359). La política completa, con las alertas conocidas, vive en el repositorio:
// aquí no se copia la tabla de alertas para que no haya dos versiones que se desactualicen.

export const metadata = {
  title: "Seguridad — StructAI",
  description: "Cómo reportar una vulnerabilidad de StructAI de forma privada y qué cuenta como problema de seguridad.",
  alternates: { canonical: "/seguridad" },
};

const POLITICA = "https://github.com/wilmerjoseperezorozco-dev/structai/blob/master/SECURITY.md";
const REPORTE = "https://github.com/wilmerjoseperezorozco-dev/structai/security/advisories/new";

export default function SeguridadPage() {
  return (
    <div className="h-full overflow-y-auto bg-ink-950 px-4 py-10">
      <div className="mx-auto max-w-2xl">
        <Link
          href="/"
          className="mb-6 inline-flex items-center gap-1.5 text-xs text-ink-400 transition hover:text-bronze-300"
        >
          <ArrowLeft size={14} />
          Inicio
        </Link>
        <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-bronze-700/40 bg-ink-900 px-3 py-1.5">
          <ShieldCheck size={14} className="text-bronze-400" />
          <span className="text-xs font-medium text-bronze-300">Seguridad</span>
        </div>
        <h1 className="mb-6 text-3xl font-bold text-concrete-50">Cómo reportar una vulnerabilidad</h1>

        <div className="space-y-6 rounded-2xl border border-ink-800 bg-ink-900/60 p-6 text-sm leading-relaxed text-ink-300">
          <section>
            <h2 className="mb-2 font-semibold text-concrete-50">No abra un issue público</h2>
            <p>
              Use el{" "}
              <a href={REPORTE} target="_blank" rel="noopener noreferrer" className="text-bronze-300 hover:underline">
                reporte privado de GitHub
              </a>{" "}
              (pestaña Security → Report a vulnerability). Indique qué componente afecta (API, web, base de datos o un
              motor), cómo reproducirlo y qué impacto observó. Si el hallazgo toca datos de usuarios, no los copie ni
              los conserve: describa lo mínimo para reproducir.
            </p>
          </section>

          <section>
            <h2 className="mb-2 font-semibold text-concrete-50">Qué esperar</h2>
            <p>
              El proyecto lo mantiene una sola persona: la respuesta es de mejor esfuerzo, sin plazo garantizado. Se
              acusa recibo, se evalúa la gravedad y se corrige antes de publicar los detalles.
            </p>
          </section>

          <section>
            <h2 className="mb-2 font-semibold text-concrete-50">Qué cuenta como vulnerabilidad</h2>
            <ul className="list-disc space-y-1 pl-5">
              <li>Saltarse la autenticación o los límites de tasa.</li>
              <li>Inyección, ejecución de código o lectura de archivos.</li>
              <li>Exposición de secretos o de datos de usuarios.</li>
              <li>Una dependencia con una vulnerabilidad explotable en este uso.</li>
            </ul>
            <p className="mt-3">
              Una cita de norma incorrecta, un cálculo que no coincide con una referencia o un precio desactualizado son
              errores importantes, pero no de seguridad: repórtelos como issue normal en el repositorio.
            </p>
          </section>

          <section>
            <h2 className="mb-2 font-semibold text-concrete-50">Política completa</h2>
            <p>
              Las versiones con soporte y las alertas conocidas sin corrección, con su razón y su exposición, están en{" "}
              <a href={POLITICA} target="_blank" rel="noopener noreferrer" className="text-bronze-300 hover:underline">
                SECURITY.md
              </a>
              .
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
