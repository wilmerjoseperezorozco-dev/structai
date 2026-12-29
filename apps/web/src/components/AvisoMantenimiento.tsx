// Aviso global de mantenimiento de la API de cálculo.
//
// 2026-12-09: la API (Cloud Run) está detenida mientras la facturación del proyecto en la nube siga
// desactivada; el sitio, la documentación y el catálogo de motores sí funcionan. El aviso se controla con
// una constante en el código (no con una variable de entorno ni con una sonda al /health), así no depende de
// CORS ni de la configuración de Vercel. Para retirarlo: API_EN_MANTENIMIENTO = false, en un PR.
// 2026-12-09 (tarde): la API volvió a funcionar en AWS Lambda; aviso retirado.
export const API_EN_MANTENIMIENTO = false;

export default function AvisoMantenimiento() {
  if (!API_EN_MANTENIMIENTO) return null;
  return (
    <div
      role="status"
      className="w-full bg-amber-100 px-4 py-2 text-center text-sm text-amber-950 dark:bg-amber-900 dark:text-amber-50"
    >
      <strong>Servicio de cálculo en mantenimiento.</strong> Por ahora no están disponibles las consultas, los
      cálculos ni los reportes; puedes seguir navegando el sitio y la documentación. Volvemos pronto.
    </div>
  );
}
