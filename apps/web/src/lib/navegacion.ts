import {
  LayoutDashboard, Calculator, Boxes, FolderOpen, User, Droplets, Mountain, Route, LineChart, Plug, Home, BookOpen, MessageSquare, LifeBuoy, Settings, Code2,
  type LucideIcon,
} from "lucide-react";

// Lanzamiento piloto (2026-08): la barra se enfoca en consulta normativa + APU para no dispersar el feedback de
// los primeros usuarios. AquAI, GeoPot, Vías, Gerencia y Vivienda siguen funcionales (código, rutas y datos
// intactos); solo se ocultan de la barra y del catálogo de Motores. Reactivar: SOLO_ENFOQUE_PILOTO = false.
export const SOLO_ENFOQUE_PILOTO = true;
const RUTAS_OCULTAS_EN_PILOTO = new Set(["/aquai", "/geopot", "/vias", "/gerencia", "/priorizacion"]);

// Sección de la barra lateral (escritorio). La barra inferior del celular muestra los mismos ítems sin secciones.
export type Seccion = "Calcular" | "Consultar" | "Conectar" | "Tu cuenta";

export interface ItemNav {
  href: string;
  label: string;
  icon: LucideIcon;
  seccion: Seccion | null; // null = arriba de todo, sin título
  /** Qué hace la pantalla, para la paleta Ctrl+K. */
  descripcion: string;
}

const NAV_ITEMS_COMPLETO: ItemNav[] = [
  { href: "/dashboard", label: "Inicio", icon: LayoutDashboard, seccion: null, descripcion: "Viga de prueba, tu plan y lo último que comprobamos" },
  { href: "/apu", label: "APU", icon: Calculator, seccion: "Calcular", descripcion: "Análisis de precios unitarios, individual o por lote en Excel" },
  { href: "/aquai", label: "AquAI", icon: Droplets, seccion: "Calcular", descripcion: "Acueducto y alcantarillado, Res. 0330" },
  { href: "/geopot", label: "GeoPot", icon: Mountain, seccion: "Calcular", descripcion: "Zona sísmica por municipio y ensayos de laboratorio" },
  { href: "/vias", label: "Vías", icon: Route, seccion: "Calcular", descripcion: "Diseño geométrico, pavimentos y materiales NTC" },
  { href: "/gerencia", label: "Gerencia", icon: LineChart, seccion: "Calcular", descripcion: "Valor ganado y tendencias de la obra" },
  { href: "/priorizacion", label: "Vivienda", icon: Home, seccion: "Calcular", descripcion: "Qué viviendas intervenir primero con un presupuesto dado" },
  // Catálogo generado de motores (desde 2026-12-14 reemplaza a la pestaña NSR-10; /nsr10 sigue enlazada desde ahí). /motores es la versión pública.
  { href: "/catalogo", label: "Motores", icon: Boxes, seccion: "Consultar", descripcion: "Qué calcula cada motor, sus normas, pruebas y límites" },
  { href: "/proyectos", label: "Proyectos", icon: FolderOpen, seccion: "Tu cuenta", descripcion: "Tus cálculos guardados, agrupados por proyecto" },
  // Función de cuenta, no un motor de dominio (issue #78): visible también en el piloto.
  { href: "/integraciones", label: "Integraciones", icon: Plug, seccion: "Conectar", descripcion: "Conectar StructAI con tu asistente de IA (MCP)" },
  { href: "/perfil", label: "Perfil", icon: User, seccion: "Tu cuenta", descripcion: "Tus datos, plan y cierre de sesión" },
];

// Pantallas que no van en la barra inferior del celular (no caben) pero sí en la lateral y en Ctrl+K.
const EXTRAS: ItemNav[] = [
  { href: "/?tab=chat", label: "Chat normativo", icon: MessageSquare, seccion: "Consultar", descripcion: "Preguntas sobre NSR-10, NTC y RAS con sus fuentes" },
  { href: "/nsr10", label: "NSR-10 por capítulos", icon: BookOpen, seccion: "Consultar", descripcion: "Títulos y capítulos de la NSR-10 para preguntar al chat" },
  { href: "/desarrolladores", label: "API", icon: Code2, seccion: "Conectar", descripcion: "Ejemplos para llamar la API desde tu código o una hoja de cálculo" },
  { href: "/ajustes", label: "Ajustes", icon: Settings, seccion: "Tu cuenta", descripcion: "Editar tus datos, cambiar la contraseña y ver tu uso del mes" },
  { href: "/ayuda", label: "Ayuda", icon: LifeBuoy, seccion: "Tu cuenta", descripcion: "Soporte, preguntas frecuentes y reportar un resultado dudoso" },
];

export function rutaVisible(href: string): boolean {
  return !SOLO_ENFOQUE_PILOTO || !RUTAS_OCULTAS_EN_PILOTO.has(href);
}

export const NAV_ITEMS = NAV_ITEMS_COMPLETO.filter((item) => rutaVisible(item.href));

/** Barra lateral y paleta: todo lo visible, con los accesos que no caben en la barra del celular. */
export const NAV_LATERAL: ItemNav[] = [...NAV_ITEMS, ...EXTRAS.filter((item) => rutaVisible(item.href))];

const ORDEN_SECCIONES: (Seccion | null)[] = [null, "Calcular", "Consultar", "Conectar", "Tu cuenta"];

export function navPorSeccion(items: ItemNav[] = NAV_LATERAL): { seccion: Seccion | null; items: ItemNav[] }[] {
  return ORDEN_SECCIONES.map((seccion) => ({ seccion, items: items.filter((i) => i.seccion === seccion) })).filter(
    (g) => g.items.length > 0
  );
}

export function esRutaActiva(href: string, pathname: string | null): boolean {
  if (!pathname || href.startsWith("/?")) return false;
  return pathname === href || pathname.startsWith(`${href}/`);
}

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
