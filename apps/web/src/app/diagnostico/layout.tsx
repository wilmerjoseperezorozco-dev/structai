import type { Metadata } from "next";

// diagnostico/page.tsx es un componente de cliente y no puede exportar metadata: va aquí. Sin este canonical la
// página heredaba el canonical "/" del layout raíz y le decía a Google que era una copia de la portada.
export const metadata: Metadata = {
  title: "Diagnóstico gratuito de vulnerabilidad sísmica de vivienda — StructAI",
  description: "Responde 10 preguntas sencillas y conoce las señales de riesgo sísmico de tu vivienda y qué hacer. Gratis y sin registro. Orientativo: no reemplaza a un ingeniero.",
  alternates: { canonical: "/diagnostico" },
  openGraph: { url: "/diagnostico", title: "Diagnóstico gratuito de vulnerabilidad sísmica de vivienda — StructAI", description: "Responde 10 preguntas sencillas y conoce las señales de riesgo sísmico de tu vivienda y qué hacer. Gratis y sin registro. Orientativo: no reemplaza a un ingeniero." },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
