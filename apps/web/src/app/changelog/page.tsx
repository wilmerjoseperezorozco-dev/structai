import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import historial from "@/data/changelog.json";

// Sale de apps/web/src/data/changelog.json, que genera scripts/inventario/changelog_web.py desde CHANGELOG.md (#359).
// Solo versiones publicadas; las limitaciones de cada versión se muestran igual que lo agregado.

export const metadata = {
  title: "Historial de cambios — StructAI",
  description: "Versiones publicadas de StructAI: qué se agregó, qué se corrigió y qué limitaciones quedaron documentadas.",
  alternates: { canonical: "/changelog" },
};

const REPO = "https://github.com/wilmerjoseperezorozco-dev/structai";

export default function ChangelogPage() {
  return (
    <div className="h-full overflow-y-auto bg-ink-950 px-4 py-10">
      <div className="mx-auto max-w-3xl">
        <Link
          href="/"
          className="mb-6 inline-flex items-center gap-1.5 text-xs text-ink-400 transition hover:text-bronze-300"
        >
          <ArrowLeft size={14} />
          Inicio
        </Link>
        <h1 className="mb-2 text-3xl font-bold text-concrete-50">Historial de cambios</h1>
        <p className="mb-8 text-sm leading-relaxed text-ink-300">
          Versiones publicadas, con lo que se agregó, lo que se corrigió y las limitaciones que quedaron documentadas.
          Los cambios posteriores a la última versión están en los{" "}
          <a href={`${REPO}/commits/master`} target="_blank" rel="noopener noreferrer" className="text-bronze-300 hover:underline">
            commits del repositorio
          </a>{" "}
          hasta que se publique la siguiente.
        </p>

        <div className="space-y-8">
          {historial.versiones.map((v) => (
            <section key={v.version} id={`v${v.version}`} className="rounded-2xl border border-ink-800 bg-ink-900/60 p-6">
              <h2 className="text-lg font-semibold text-concrete-50">
                <span className="font-mono text-bronze-300">v{v.version}</span>
                {v.titulo ? <span> — {v.titulo}</span> : null}
              </h2>
              {v.periodo ? <p className="mb-4 mt-1 text-xs text-ink-500">{v.periodo}</p> : null}
              {v.secciones.map((s) => (
                <div key={s.titulo} className="mb-4 last:mb-0">
                  <h3 className="mb-1.5 text-sm font-medium text-ink-100">{s.titulo}</h3>
                  <ul className="list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-ink-300">
                    {s.items.map((it, i) => (
                      <li key={i}>{it}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </section>
          ))}
        </div>

        <p className="mt-8 text-xs text-ink-500">
          Las versiones anteriores a la {historial.versiones.at(-1)?.version} están en los{" "}
          <a href={`${REPO}/releases`} target="_blank" rel="noopener noreferrer" className="text-bronze-300 hover:underline">
            releases de GitHub
          </a>
          .
        </p>
      </div>
    </div>
  );
}
