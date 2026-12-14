import { LayoutDashboard, Calculator, Boxes, FolderOpen, User, Droplets, Mountain, Route, LineChart, Plug, Home } from "lucide-react";

// Lanzamiento piloto (2026-08): la barra se enfoca en consulta normativa + APU para no dispersar el feedback de
// los primeros usuarios. AquAI, GeoPot, Vías, Gerencia y Vivienda siguen funcionales (código, rutas y datos
// intactos); solo se ocultan de la barra y del catálogo de Motores. Reactivar: SOLO_ENFOQUE_PILOTO = false.
export const SOLO_ENFOQUE_PILOTO = true;
const RUTAS_OCULTAS_EN_PILOTO = new Set(["/aquai", "/geopot", "/vias", "/gerencia", "/priorizacion"]);

const NAV_ITEMS_COMPLETO = [
  { href: "/dashboard", label: "Inicio", icon: LayoutDashboard },
  { href: "/apu", label: "APU", icon: Calculator },
  { href: "/aquai", label: "AquAI", icon: Droplets },
  { href: "/geopot", label: "GeoPot", icon: Mountain },
  { href: "/vias", label: "Vías", icon: Route },
  { href: "/gerencia", label: "Gerencia", icon: LineChart },
  { href: "/priorizacion", label: "Vivienda", icon: Home },
  // Catálogo generado de motores (desde 2026-12-14 reemplaza a la pestaña NSR-10; /nsr10 sigue enlazada desde ahí). /motores es la versión pública.
  { href: "/catalogo", label: "Motores", icon: Boxes },
  { href: "/proyectos", label: "Proyectos", icon: FolderOpen },
  // Función de cuenta, no un motor de dominio (issue #78): visible también en el piloto.
  { href: "/integraciones", label: "Integraciones", icon: Plug },
  { href: "/perfil", label: "Perfil", icon: User },
];

export function rutaVisible(href: string): boolean {
  return !SOLO_ENFOQUE_PILOTO || !RUTAS_OCULTAS_EN_PILOTO.has(href);
}

export const NAV_ITEMS = NAV_ITEMS_COMPLETO.filter((item) => rutaVisible(item.href));

// Pantalla de la app que usa cada paquete. Un motor sin pantalla (o con la pantalla oculta en el piloto) se muestra
// en el catálogo como «por API»: así un motor nuevo aparece solo, sin tocar este archivo, con el estado que declara
// motores.json. Solo hay que agregar una línea aquí cuando un motor estrena pantalla propia.
const PANTALLA_POR_PAQUETE: Record<string, string> = {
  "motor-apu": "/apu",
  "motor-aquai": "/aquai",
  "motor-geopot": "/geopot",
  "motor-vias": "/vias",
  "motor-gerencia": "/gerencia",
  "motor-priorizacion": "/priorizacion",
  "motor-vulnerabilidad-vivienda": "/priorizacion",
};

export function pantallaDe(paquete: string): string | null {
  const ruta = PANTALLA_POR_PAQUETE[paquete];
  return ruta && rutaVisible(ruta) ? ruta : null;
}
