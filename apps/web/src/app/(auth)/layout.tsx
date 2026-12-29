import type { Metadata } from "next";

// Ingreso y recuperación de contraseña: sin valor en buscadores y sin el
// canonical "/" heredado del layout raíz (docs/PROTOCOLO_CALIDAD.md, R7).
export const metadata: Metadata = {
  robots: { index: false, follow: false },
  alternates: { canonical: null },
};

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return children;
}
