import type { Metadata } from "next";

// pricing/page.tsx es un componente de cliente y no puede exportar metadata: va aquí. Sin este canonical la
// página heredaba el canonical "/" del layout raíz y le decía a Google que era una copia de la portada.
export const metadata: Metadata = {
  title: "Planes y precios — StructAI",
  description: "Plan gratuito y plan Pro de StructAI: APU con precios Construdata, consultas a la NSR-10 con cita exacta y motores de cálculo para ingeniería civil en Colombia.",
  alternates: { canonical: "/pricing" },
  openGraph: { url: "/pricing", title: "Planes y precios — StructAI", description: "Plan gratuito y plan Pro de StructAI: APU con precios Construdata, consultas a la NSR-10 con cita exacta y motores de cálculo para ingeniería civil en Colombia." },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
