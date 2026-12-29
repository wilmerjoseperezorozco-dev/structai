import type { Metadata } from "next";
import CascaraApp from "./cascara-app";

// Las páginas de la app viven detrás del login: no deben indexarse ni heredar
// el canonical "/" del layout raíz (que le diría a Google que son copias de la
// portada). La navegación y el guard de sesión siguen en cascara-app.tsx, que
// es de cliente y por eso no puede exportar metadata (docs/PROTOCOLO_CALIDAD.md, R7).
export const metadata: Metadata = {
  robots: { index: false, follow: false },
  alternates: { canonical: null },
};

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return <CascaraApp>{children}</CascaraApp>;
}
