import type { MetadataRoute } from "next";

// Genera /sitemap.xml en runtime. No existía ninguno antes (verificado:
// 404 en vivo). Solo las rutas públicas reales fuera del grupo (app)
// autenticado -- landing, precios, legales, y /diagnostico (herramienta
// gratuita sin login, pensada para compartirse directo -- ver robots.ts).
export default function sitemap(): MetadataRoute.Sitemap {
  const base = "https://www.structai.online";
  // Fecha fija de la última revisión del contenido público: si cambia en cada petición, Google aprende a ignorarla.
  const ahora = new Date("2026-12-02");
  return [
    { url: `${base}/`, lastModified: ahora, changeFrequency: "weekly", priority: 1 },
    { url: `${base}/diagnostico`, lastModified: ahora, changeFrequency: "monthly", priority: 0.9 },
    { url: `${base}/comparacion`, lastModified: ahora, changeFrequency: "monthly", priority: 0.6 },
    { url: `${base}/motores`, lastModified: ahora, changeFrequency: "weekly", priority: 0.8 },
    { url: `${base}/changelog`, lastModified: ahora, changeFrequency: "monthly", priority: 0.4 },
    { url: `${base}/seguridad`, lastModified: ahora, changeFrequency: "yearly", priority: 0.2 },
    { url: `${base}/pricing`, lastModified: ahora, changeFrequency: "monthly", priority: 0.7 },
    { url: `${base}/terminos`, lastModified: ahora, changeFrequency: "yearly", priority: 0.2 },
    { url: `${base}/privacidad`, lastModified: ahora, changeFrequency: "yearly", priority: 0.2 },
  ];
}
