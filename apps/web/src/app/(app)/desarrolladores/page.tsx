"use client";

import Link from "next/link";
import { Code2, ExternalLink } from "lucide-react";
import BloqueCodigo from "@/components/BloqueCodigo";
import { PLANES } from "@/lib/freemium";

// Guía de la API para quien quiere usar StructAI desde su código, una hoja de cálculo o un script (#210).
// Los ejemplos usan los mismos endpoints que la app; los esquemas completos están en /docs (OpenAPI).

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

const CASOS = [
  {
    titulo: "Preguntar por la norma",
    texto:
      "La misma consulta del chat: detecta el tema (NSR-10, NTC, RAS, precios) y responde con los numerales citados y las fuentes. Gasta una consulta de tu cupo.",
    codigo: `curl -X POST ${BASE}/consultar \\
  -H "Authorization: Bearer $TOKEN" \\
  -H "Content-Type: application/json" \\
  -d '{"pregunta": "¿Cuál es el recubrimiento mínimo de una viga expuesta a la intemperie?"}'`,
  },
  {
    titulo: "Ver el catálogo de APU",
    texto: "Lista las actividades con su precio unitario, la banda P5–P95 de la simulación Monte Carlo y la norma de referencia. No necesita token ni gasta cupo.",
    codigo: `curl ${BASE}/apu/list`,
  },
  {
    titulo: "Calcular un APU",
    texto: "Desglose por insumo de una actividad del catálogo para la cantidad que indiques. Usa el id que devuelve /apu/list. Gasta un APU de tu cupo.",
    codigo: `curl -X POST ${BASE}/apu/calculate \\
  -H "Authorization: Bearer $TOKEN" \\
  -F actividad_id=C.COL.40X30 \\
  -F cantidad=12`,
  },
  {
    titulo: "Presupuesto completo desde Excel",
    texto:
      "Descarga la plantilla, llena una fila por actividad y súbela (hasta 200 filas): recibes el archivo con el presupuesto calculado y una fila de total. Una fila con error queda marcada sin detener las demás. Cada fila calculada gasta un APU.",
    codigo: `curl -o plantilla.xlsx ${BASE}/apu/plantilla

curl -X POST ${BASE}/apu/calculate-batch \\
  -H "Authorization: Bearer $TOKEN" \\
  -F archivo=@plantilla.xlsx \\
  -o presupuesto.xlsx`,
  },
];

export default function DesarrolladoresPage() {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-6">
      <div className="flex items-center gap-4">
        <div className="flex h-14 w-14 flex-shrink-0 items-center justify-center rounded-2xl bg-brand-600">
          <Code2 size={26} className="text-ink-950" aria-hidden />
        </div>
        <div className="min-w-0">
          <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">API</h1>
          <p className="text-xs text-concrete-400">Usa los cálculos de StructAI desde tu código, un script o una hoja de cálculo</p>
        </div>
      </div>

      <section className="space-y-2 rounded-2xl border border-concrete-700 bg-concrete-800 p-4 text-sm text-concrete-300">
        <h2 className="text-sm font-semibold text-concrete-50">Antes de empezar</h2>
        <ul className="list-disc space-y-1.5 pl-5 text-xs text-concrete-400">
          <li>
            Cada petición se identifica con el token de tu sesión. El botón «Copiar con mi token» lo pone en el ejemplo por ti.
            No lo compartas: funciona como tu contraseña mientras la sesión esté abierta, por lo general una hora.
          </li>
          <li>
            Las llamadas gastan los mismos cupos que la app. En el plan Gratis son {PLANES.free.consultas_por_mes} consultas y{" "}
            {PLANES.free.apu_por_mes} APU al mes; si se agotan, la API responde 402.
          </li>
          <li>
            Los ejemplos están en curl. En PowerShell escribe <code className="text-concrete-200">curl.exe</code> (no{" "}
            <code className="text-concrete-200">curl</code>, que allí es otro comando) y cambia{" "}
            <code className="text-concrete-200">\</code> al final de línea por <code className="text-concrete-200">`</code>.
          </li>
        </ul>
      </section>

      {CASOS.map((c) => (
        <section key={c.titulo} className="space-y-3 rounded-2xl border border-concrete-700 bg-concrete-800 p-4">
          <div>
            <h2 className="text-sm font-semibold text-concrete-50">{c.titulo}</h2>
            <p className="mt-1 text-xs text-concrete-400">{c.texto}</p>
          </div>
          <BloqueCodigo codigo={c.codigo} conToken />
        </section>
      ))}

      <section className="space-y-2 rounded-2xl border border-concrete-700 bg-concrete-800 p-4">
        <h2 className="text-sm font-semibold text-concrete-50">Los demás motores</h2>
        <p className="text-xs text-concrete-400">
          Viento, licuación, pilotes, cargas y el resto de motores tienen su propio endpoint. La referencia completa, con cada
          campo, sus unidades y una opción para probarlo, está en la documentación OpenAPI. En{" "}
          <Link href="/catalogo" className="text-brand-400 hover:underline">
            Motores
          </Link>{" "}
          ves qué calcula cada uno y sus límites.
        </p>
        <a
          href={`${BASE}/docs`}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-400 hover:underline"
        >
          Abrir la documentación de la API <ExternalLink size={12} aria-hidden />
        </a>
      </section>

      <p className="text-xs text-concrete-500">
        ¿Prefieres usarlo desde Claude u otro asistente sin escribir código?{" "}
        <Link href="/integraciones" className="text-brand-400 hover:underline">
          Conéctalo por MCP
        </Link>
        .
      </p>
    </div>
  );
}
