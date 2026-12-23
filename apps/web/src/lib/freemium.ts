import type { UserPlan } from "./supabase";

/** Compras de Pro en pausa por decisión de Wilmer (2026-12-23). Con `false` la web no muestra ningún camino para pagar. Es la
 * misma decisión que COBROS_ACTIVOS en apps/api/pagos.py (test_pagos_wompi.py las compara). Los planes ya pagados siguen igual. */
export const COBROS_ACTIVOS: boolean = false;

/** Links de pago de precio fijo, creados en el panel de Wompi el 2026-12-22. Respaldo de POST /pagos/checkout: aquí el plan
 * se activa a mano, con el correo que el pagador escribe. Si cambia un precio hay que crear otro link: no se editan. */
export const LINKS_WOMPI = {
  mensual: "https://checkout.wompi.co/l/qXUqdN",
  anual: "https://checkout.wompi.co/l/JcrLsr",
};

export const PLANES = {
  free: {
    nombre: "Gratis",
    precio_mes: 0,
    precio_anual: 0,
    apu_por_mes: 5,
    // Agregado 2026-09-01: hasta ahora el chat (/ask, /consultar) no tenía
    // ningún límite por plan -- espejo del LIMITE_CHAT_MES_FREE real que
    // aplica apps/api/main.py (verificar_limite_chat_mes), contando filas
    // reales de consultas_history por mes. 10/mes decidido explícitamente:
    // alcanza para evaluar el producto, un uso profesional diario lo agota
    // en una semana.
    consultas_por_mes: 10,
    proyectos_max: 1,
  },
  // Precio decidido por Wilmer el 2026-12-22. Con el anterior ($9.900) la comisión de Wompi (2,65 % + $700, más IVA) se
  // llevaba el 11,6 %; con este, el 4,5 %. El anual son diez meses.
  // precio_mes son 30 días y precio_anual 365, sin renovación. pagos.py cobra estos mismos valores.
  pro: {
    nombre: "Pro",
    precio_mes: 59900,
    precio_anual: 599000,
    apu_por_mes: Infinity,
    consultas_por_mes: 300,
    proyectos_max: Infinity,
  },
  // Cotización a medida, no autoservicio: todavía no hay ni un solo cliente
  // institucional (universidad, constructora) para calibrar un precio fijo
  // de catálogo — fijar uno ahora arriesgaría subvalorar el primer contrato
  // real. El CTA en /pricing lleva a contacto directo, no a Wompi.
  enterprise: {
    nombre: "Enterprise",
    precio_mes: null,
    precio_anual: null,
    apu_por_mes: Infinity,
    consultas_por_mes: Infinity,
    proyectos_max: Infinity,
  },
} satisfies Record<UserPlan, object>;

export function puedeCalcularAPU(plan: UserPlan, usados: number): boolean {
  const limite = PLANES[plan].apu_por_mes;
  return limite === Infinity || usados < limite;
}

export function puedeCrearProyecto(plan: UserPlan, count: number): boolean {
  const max = PLANES[plan].proyectos_max;
  return max === Infinity || count < max;
}

export function formatCOP(n: number): string {
  return new Intl.NumberFormat("es-CO", {
    style: "currency",
    currency: "COP",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(n);
}

/** Plan vigente: un período pagado que ya venció cuenta como Gratis, igual que en la API (_plan_usuario). */
export function planVigente(perfil: { plan?: string | null; plan_vence?: string | null } | null | undefined): UserPlan {
  if (perfil?.plan_vence && new Date(perfil.plan_vence) <= new Date()) return "free";
  return perfil?.plan === "pro" || perfil?.plan === "enterprise" ? perfil.plan : "free";
}
