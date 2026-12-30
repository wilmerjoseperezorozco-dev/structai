import type { Metadata, Viewport } from "next";
import { Analytics } from "@vercel/analytics/next";
import Script from "next/script";
import localFont from "next/font/local";
import "./globals.css";
import AvisoMantenimiento from "@/components/AvisoMantenimiento";

// Fuentes servidas desde el repositorio (src/app/fonts, SIL OFL 1.1; ver fonts/FUENTES.md) en vez de
// next/font/google: la descarga desde Google en cada compilación fallaba de forma intermitente en Vercel.
// Son las versiones variables (eje de peso), así que cubren los pesos que antes se pedían uno por uno.
const inter = localFont({
  src: "./fonts/inter-latin-wght-normal.woff2",
  weight: "100 900",
  variable: "--font-sans",
  display: "swap",
});

const jetbrainsMono = localFont({
  src: "./fonts/jetbrains-mono-latin-wght-normal.woff2",
  weight: "100 800",
  variable: "--font-mono",
  display: "swap",
});

// Serif editorial para el titular de la landing (hero) — carácter
// institucional, en contraste deliberado con Inter (cuerpo) y JetBrains
// Mono (datos/citas). No se usa en el resto de la app.
const fraunces = localFont({
  src: "./fonts/fraunces-latin-wght-normal.woff2",
  weight: "100 900",
  variable: "--font-display",
  display: "swap",
});

const TITULO = "StructAI: cálculo estructural y NSR-10 en Colombia";
const DESCRIPCION =
  "Diseña pórticos de concreto, verifica vigas y pregunta por la NSR-10. Cada cálculo muestra la ecuación, las unidades y la norma, y se abstiene fuera de lo que sabe resolver.";

export const metadata: Metadata = {
  // metadataBase resuelve las URLs relativas de openGraph/twitter (og:image,
  // canonical) a absolutas -- sin esto Next.js las deja relativas y la
  // mayoría de crawlers sociales (LinkedIn, WhatsApp, Google) las ignoran.
  metadataBase: new URL("https://www.structai.online"),
  title: TITULO,
  description: DESCRIPCION,
  keywords: [
    "NSR-10", "norma sismo resistente Colombia", "ingeniería civil Colombia",
    "cálculo estructural", "APU precios unitarios", "diagnóstico vulnerabilidad sísmica",
    "Resolución 0330", "SGSST", "INVIAS", "diseño sismorresistente",
  ],
  authors: [{ name: "Wilmer José Pérez Orozco" }],
  manifest: "/manifest.json",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "StructAI",
  },
  icons: {
    icon: "/icon-192.png",
    apple: "/icon-192.png",
  },
  alternates: {
    canonical: "/",
  },
  openGraph: {
    type: "website",
    locale: "es_CO",
    url: "https://www.structai.online",
    siteName: "StructAI",
    title: TITULO,
    description: DESCRIPCION,
    // La imagen 1200×630 sale de opengraph-image.tsx (convención de archivo de Next).
  },
  twitter: {
    card: "summary_large_image",
    title: TITULO,
    description: DESCRIPCION,
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  // Sin maximumScale ni userScalable: bloquear el zoom impide ampliar el texto (WCAG 1.4.4).
  themeColor: "#FFFFFF",
};

// Datos estructurados (schema.org) -- le dicen a Google explícitamente que
// StructAI, el perfil de GitHub y el de LinkedIn son la misma persona/marca
// (propiedad "sameAs" = el mecanismo real que usan los buscadores para
// enlazar identidades, no solo un link visual). Contenido 100% estático,
// sin ningún dato de usuario -- por eso dangerouslySetInnerHTML es seguro
// aquí (ver rules/react/security.md: fuente bajo control total, nunca
// entrada externa).
const JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Person",
      "@id": "https://www.structai.online/#persona",
      name: "Wilmer José Pérez Orozco",
      jobTitle: "Ingeniero civil · Polímata en IA aplicada",
      url: "https://www.structai.online",
      sameAs: [
        "https://github.com/wilmerjoseperezorozco-dev",
        "https://www.linkedin.com/in/wilmerperez-ai/",
      ],
    },
    {
      // Hay otros productos llamados StructAI: el nombre alterno le dice al buscador cuál es este sitio.
      "@type": "WebSite",
      "@id": "https://www.structai.online/#sitio",
      name: "StructAI",
      alternateName: ["structai.online", "StructAI Colombia"],
      url: "https://www.structai.online/",
      inLanguage: "es-CO",
      publisher: { "@id": "https://www.structai.online/#persona" },
    },
    {
      "@type": "SoftwareApplication",
      "@id": "https://www.structai.online/#software",
      name: "StructAI",
      applicationCategory: "BusinessApplication",
      operatingSystem: "Web",
      url: "https://www.structai.online",
      description: DESCRIPCION,
      author: { "@id": "https://www.structai.online/#persona" },
      // Google exige price y priceCurrency en Offer; el plan gratuito es el precio de entrada.
      offers: { "@type": "Offer", price: "0", priceCurrency: "COP", availability: "https://schema.org/InStock" },
    },
  ],
};

const UMAMI_ID = process.env.NEXT_PUBLIC_UMAMI_WEBSITE_ID;
const UMAMI_SRC = process.env.NEXT_PUBLIC_UMAMI_SCRIPT_URL;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  // suppressHydrationWarning: app/page.tsx puede marcar data-app en <html> antes de que React arranque.
  return (
    <html lang="es" suppressHydrationWarning className={`h-full ${inter.variable} ${jetbrainsMono.variable} ${fraunces.variable}`}>
      <head>
        <script
          type="application/ld+json"
          // eslint-disable-next-line react/no-danger
          dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD) }}
        />
      </head>
      <body className="h-full font-sans">
        <AvisoMantenimiento />
        {children}
        <Analytics />
        {UMAMI_ID && UMAMI_SRC ? (
          <Script src={UMAMI_SRC} data-website-id={UMAMI_ID} data-do-not-track="true" strategy="afterInteractive" />
        ) : null}
      </body>
    </html>
  );
}
