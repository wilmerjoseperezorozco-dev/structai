"use client";

import Link from "next/link";
import { AlertTriangle, ExternalLink, LifeBuoy, Mail } from "lucide-react";
import { PLANES } from "@/lib/freemium";
import { REPO_URL } from "@/components/Marca";

// Ayuda (#210): canal de soporte, preguntas frecuentes y reporte de un resultado dudoso. En una herramienta de cálculo
// el reporte de un resultado que no cuadra es lo más valioso que puede mandar un usuario, así que va primero.

const CORREO = "ventas@structai.online";

function mailto(asunto: string, cuerpo: string): string {
  return `mailto:${CORREO}?subject=${encodeURIComponent(asunto)}&body=${encodeURIComponent(cuerpo)}`;
}

const REPORTE = mailto(
  "Resultado dudoso en StructAI",
  [
    "Pantalla o motor:",
    "Datos que ingresé:",
    "Resultado que dio StructAI:",
    "Resultado que esperaba y de dónde sale (numeral, tabla, libro o software):",
    "",
    "Si puedes, adjunta una captura.",
  ].join("\n")
);

const SOPORTE = mailto("Soporte StructAI", "Cuéntanos qué pasó y en qué pantalla:\n");

const PREGUNTAS: { p: string; r: React.ReactNode }[] = [
  {
    p: "¿Cuántas consultas y APU tengo?",
    r: (
      <>
        En el plan Gratis, {PLANES.free.consultas_por_mes} consultas al chat y {PLANES.free.apu_por_mes} APU al mes. El conteo
        se reinicia el primer día de cada mes. Lo que llevas usado está en{" "}
        <Link href="/ajustes" className="text-brand-400 hover:underline">
          Ajustes
        </Link>
        . Con Pro no hay tope.
      </>
    ),
  },
  {
    p: "¿Por qué a veces el chat dice que no puede responder?",
    r: "Cuando no encuentra el numeral que respalda la respuesta, prefiere decirlo antes que inventarlo. Reformula la pregunta con el título o el capítulo de la norma, por ejemplo «NSR-10 C.7.7», y suele encontrarlo.",
  },
  {
    p: "¿Puedo firmar un diseño con lo que calcula StructAI?",
    r: "No por sí solo. Los resultados son una verificación de apoyo: la responsabilidad del diseño es del ingeniero que lo firma, que debe revisar los datos de entrada, las hipótesis y los límites de cada motor (están en Motores).",
  },
  {
    p: "¿De dónde salen los precios de los APU?",
    r: "Del catálogo de precios StructAI 2026 para Barranquilla. Cada precio trae la banda P5–P95 de una simulación Monte Carlo, que muestra cuánto varía el precio si cambian los rendimientos, los precios y las cantidades dentro de rangos supuestos (no es un intervalo de confianza). En otras ciudades conviene ajustarlo a los precios locales.",
  },
  {
    p: "Pagué Pro y sigo en Gratis",
    r: (
      <>
        Si pagaste desde tu cuenta, el plan se activa solo cuando Wompi confirma el pago; algunos medios, como PSE, tardan unos
        minutos. Si pagaste con un link, lo activamos a mano. Si pasa un día y no ves el cambio, escríbenos con el correo de tu
        cuenta y el comprobante a{" "}
        <a href={SOPORTE} className="text-brand-400 hover:underline">
          {CORREO}
        </a>
        .
      </>
    ),
  },
  {
    p: "¿Qué hacen con mis datos?",
    r: (
      <>
        Guardamos tus consultas y cálculos para tu historial y no los vendemos. El detalle, y cómo pedir una copia o el
        borrado, está en la{" "}
        <Link href="/privacidad" className="text-brand-400 hover:underline">
          política de privacidad
        </Link>
        .
      </>
    ),
  },
];

export default function AyudaPage() {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-6">
      <div className="flex items-center gap-4">
        <div className="flex h-14 w-14 flex-shrink-0 items-center justify-center rounded-2xl bg-brand-600">
          <LifeBuoy size={26} className="text-ink-950" aria-hidden />
        </div>
        <div className="min-w-0">
          <h1 className="font-display text-3xl font-semibold tracking-tight text-navy-900">Ayuda</h1>
          <p className="text-xs text-concrete-400">Soporte, preguntas frecuentes y reportes de resultados</p>
        </div>
      </div>

      <section className="space-y-3 rounded-2xl border border-brand-700 bg-concrete-800 p-4">
        <div className="flex items-start gap-3">
          <AlertTriangle size={18} className="mt-0.5 shrink-0 text-brand-400" aria-hidden />
          <div>
            <h2 className="text-sm font-semibold text-concrete-50">¿Un resultado no te cuadra?</h2>
            <p className="mt-1 text-xs text-concrete-400">
              Cuéntanos qué datos ingresaste, qué dio StructAI y qué esperabas, con la fuente. Revisamos cada reporte contra
              la norma, y si el error es nuestro lo corregimos y lo publicamos en las novedades.
            </p>
          </div>
        </div>
        <a
          href={REPORTE}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3 py-2 text-xs font-semibold text-ink-950 hover:bg-brand-500"
        >
          <Mail size={14} aria-hidden /> Reportar un resultado
        </a>
      </section>

      <section className="space-y-3 rounded-2xl border border-concrete-700 bg-concrete-800 p-4">
        <h2 className="text-sm font-semibold text-concrete-50">Escríbenos</h2>
        <p className="text-xs text-concrete-400">
          Para problemas con tu cuenta, el pago o una pantalla que no funciona, escribe a{" "}
          <a href={SOPORTE} className="text-brand-400 hover:underline">
            {CORREO}
          </a>
          . Si conoces GitHub, también puedes abrir un reporte público en el repositorio.
        </p>
        <div className="flex flex-wrap gap-2">
          <a
            href={SOPORTE}
            className="inline-flex items-center gap-2 rounded-lg border border-concrete-600 px-3 py-1.5 text-xs font-medium text-concrete-100 hover:border-concrete-400"
          >
            <Mail size={14} aria-hidden /> Escribir a soporte
          </a>
          <a
            href={`${REPO_URL}/issues/new`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 rounded-lg border border-concrete-600 px-3 py-1.5 text-xs font-medium text-concrete-100 hover:border-concrete-400"
          >
            Abrir un reporte en GitHub <ExternalLink size={12} aria-hidden />
          </a>
        </div>
      </section>

      <section className="space-y-1">
        <h2 className="px-1 pb-2 text-sm font-semibold text-concrete-50">Preguntas frecuentes</h2>
        {PREGUNTAS.map(({ p, r }) => (
          <details key={p} className="group rounded-xl border border-concrete-700 bg-concrete-800 px-4 py-3">
            <summary className="cursor-pointer text-sm text-concrete-100 marker:text-concrete-500">{p}</summary>
            <p className="mt-2 text-xs leading-relaxed text-concrete-400">{r}</p>
          </details>
        ))}
      </section>

      <p className="text-xs text-concrete-500">
        ¿Qué cambió hace poco?{" "}
        <Link href="/changelog" className="text-brand-400 hover:underline">
          Ver las novedades
        </Link>
        .
      </p>
    </div>
  );
}
