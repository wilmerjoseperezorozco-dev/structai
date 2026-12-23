/** @type {import('next').NextConfig} */

// next-pwa (original) no se actualiza desde agosto de 2022 y arrastraba
// vulnerabilidades reales en su cadena workbox-build/rollup-plugin-terser/
// serialize-javascript (RCE, CVSS 8.1 — build-time, no explotable en runtime,
// pero igual deuda real). Migrado a @ducanh2912/next-pwa, el fork
// activamente mantenido de la comunidad (auditoría de seguridad 2026-08-01).
//
// Estrategias de caché del Service Worker (Workbox, vía next-pwa).
// runtimeCachingDefecto trae las reglas por defecto del paquete (fuentes,
// imágenes, JS/CSS) — se conservan y se antepone la regla propia para el
// backend FastAPI.
const withPWAInit = require("@ducanh2912/next-pwa").default;
const { runtimeCaching: runtimeCachingDefecto } = require("@ducanh2912/next-pwa");
const { withSentryConfig } = require("@sentry/nextjs");

const runtimeCaching = [
  {
    // GET al backend (health check, catálogo APU, etc.): Network First
    // cayendo a caché — intenta red primero (datos frescos), y si no hay
    // señal (sótano, zona rural) sirve la última respuesta guardada.
    // Los endpoints POST (/ask, /consultar) NO se cachean aquí a propósito:
    // el Cache API del navegador solo intercepta peticiones GET: esas
    // respuestas se persisten aparte, a nivel de app, en localStorage
    // (ver apps/web/src/components/Chat.tsx).
    urlPattern: ({ url, request }) =>
      request.method === "GET" && url.pathname.match(/^\/(health|apu\/list)/),
    handler: "NetworkFirst",
    options: {
      cacheName: "construdata-api-cache",
      networkTimeoutSeconds: 5, // si no responde en 5s, sirve la caché
      expiration: {
        maxEntries: 32,
        maxAgeSeconds: 24 * 60 * 60, // 1 día
      },
      cacheableResponse: { statuses: [0, 200] },
    },
  },
  ...runtimeCachingDefecto,
];

const withPWA = withPWAInit({
  dest: "public",
  register: true,
  disable: process.env.NODE_ENV === "development",
  workboxOptions: {
    runtimeCaching,
  },
});

// Cabeceras de seguridad de todas las páginas (la API ya envía las suyas desde main.py; HSTS lo pone Vercel).
// La CSP solo fija lo que no depende de scripts ni estilos: nadie puede incrustar la web en un marco, ni cambiar la
// base de las URL, ni cargar plugins. Restringir script-src exige nonces y se trataría aparte.
const CABECERAS_SEGURIDAD = [
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(self), geolocation=()" },
];

const nextConfig = {
  reactStrictMode: true,
  async headers() {
    return [{ source: "/:path*", headers: CABECERAS_SEGURIDAD }];
  },
  // shared-types (packages/shared-types) se consume como dependencia local
  // vía "file:" — no publica JS compilado, así que Next debe transpilar su
  // TypeScript fuente igual que el resto de la app.
  transpilePackages: ["shared-types"],
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
  },
};

// withSentryConfig sube sourcemaps a Sentry en build (traces legibles con
// nombres de archivo/línea reales en vez de código minificado) — solo
// funciona con SENTRY_AUTH_TOKEN configurado (org/project en Sentry, no el
// DSN). Sin esas env vars el plugin se desactiva solo (silent: true evita
// que el build falle o llene la consola de warnings mientras tanto).
module.exports = withSentryConfig(withPWA(nextConfig), {
  org: process.env.SENTRY_ORG,
  project: process.env.SENTRY_PROJECT,
  authToken: process.env.SENTRY_AUTH_TOKEN,
  silent: true,
  // disableLogger deprecado en @sentry/nextjs v10 (movido a
  // webpack.treeshake.removeDebugLogging, confirmado con el warning real de
  // build del 2026-08-26 al subir de v8 a v10.71.0) -- mismo efecto real:
  // elimina las llamadas Sentry.logger.* del bundle final por tree-shaking.
  webpack: {
    treeshake: {
      removeDebugLogging: true,
    },
  },
  widenClientFileUpload: false,
  sourcemaps: {
    disable: !process.env.SENTRY_AUTH_TOKEN,
  },
});
