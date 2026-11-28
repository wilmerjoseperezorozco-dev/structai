import type { Metadata } from "next";

// comparacion/page.tsx es un componente de cliente y no puede exportar metadata: va aquí. Sin este canonical la
// página heredaba el canonical "/" del layout raíz y le decía a Google que era una copia de la portada.
export const metadata: Metadata = {
  title: "StructAI frente a un asistente general de IA — StructAI",
  description: "Qué cambia cuando la respuesta cita la norma colombiana exacta (NSR-10, Resolución 0330, NTC) y el cálculo declara ecuación, unidades y supuestos.",
  alternates: { canonical: "/comparacion" },
  openGraph: { url: "/comparacion", title: "StructAI frente a un asistente general de IA — StructAI", description: "Qué cambia cuando la respuesta cita la norma colombiana exacta (NSR-10, Resolución 0330, NTC) y el cálculo declara ecuación, unidades y supuestos." },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
