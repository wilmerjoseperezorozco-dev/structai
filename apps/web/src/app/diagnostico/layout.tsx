import type { Metadata } from "next";

// diagnostico/page.tsx es un componente de cliente y no puede exportar metadata: va aquí. Sin este canonical la
// página heredaba el canonical "/" del layout raíz y le decía a Google que era una copia de la portada.
export const metadata: Metadata = {
  title: "Diagnóstico gratuito de vulnerabilidad sísmica de vivienda — StructAI",
  description: "Evalúe en minutos la vulnerabilidad sísmica de una vivienda de mampostería de 1 o 2 pisos con el checklist de 15 criterios de la AIS (NSR-10 Título E). Gratis y sin registro.",
  alternates: { canonical: "/diagnostico" },
  openGraph: { url: "/diagnostico", title: "Diagnóstico gratuito de vulnerabilidad sísmica de vivienda — StructAI", description: "Evalúe en minutos la vulnerabilidad sísmica de una vivienda de mampostería de 1 o 2 pisos con el checklist de 15 criterios de la AIS (NSR-10 Título E). Gratis y sin registro." },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
