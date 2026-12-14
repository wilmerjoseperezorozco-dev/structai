import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // Tema claro (2026-12-11, issue #210). La app se escribió en tema oscuro con estas cuatro escalas; para pasarla
        // a clara sin reescribir ~1200 clases, cada escala se reasignó por USO, no por luminosidad:
        //   - concrete/ink (neutros): 900/950 eran fondos → ahora fondo claro y blanco; 100–400 eran texto claro →
        //     ahora texto negro y grafito; 700/800 eran bordes y tarjetas → ahora líneas grises y blanco.
        //   - brand/bronze (acento): 100–400 eran texto sobre fondo oscuro → ahora naranja oscuro legible sobre blanco;
        //     500–700 son rellenos de botón → naranja oscuro con texto blanco a 5,0:1 (#B4530C; el #C25A12 anterior daba 4,41:1);
        //     900/950 eran tintes oscuros → ahora tintes naranja muy claros.
        // Colores del logo: azul marino #13294B (estructura) y naranja #E07A1F (IA). "navy" es la escala nueva para
        // lo que se escriba de aquí en adelante; los números ya tienen el sentido normal (50 claro, 950 oscuro).
        navy: {
          50:  "#EEF2F8",
          100: "#D7E0EE",
          200: "#AFC1DC",
          300: "#7F9BC4",
          400: "#4F74A8",
          500: "#2E558C",
          600: "#1F4170",
          700: "#13294B",
          800: "#0E1F39",
          900: "#0A1628",
          950: "#060E1A",
        },
        brand: {
          50:  "#7A3A08",
          100: "#7A3A08",
          200: "#8A420A",
          300: "#9A4A0B",
          400: "#AD510C",
          500: "#B4530C",
          600: "#9A4A0B",
          700: "#93430A",
          800: "#F2C9A3",
          900: "#FDEBDD",
          950: "#FFF5EC",
        },
        bronze: {
          50:  "#7A3A08",
          100: "#7A3A08",
          200: "#8A420A",
          300: "#9A4A0B",
          400: "#AD510C",
          500: "#B4530C",
          600: "#9A4A0B",
          700: "#93430A",
          800: "#F2C9A3",
          900: "#FDEBDD",
          950: "#FFF5EC",
        },
        concrete: {
          50:  "#000000",
          100: "#000000",
          200: "#14181D",
          300: "#262C34",
          400: "#3C444E",
          500: "#56606B",
          600: "#8A929C",
          700: "#DCE1E7",
          750: "#EEF1F4",
          800: "#FFFFFF",
          900: "#F4F6F9",
          950: "#FFFFFF",
        },
        ink: {
          50:  "#000000",
          100: "#000000",
          200: "#14181D",
          300: "#262C34",
          400: "#3C444E",
          500: "#56606B",
          600: "#8A929C",
          700: "#DCE1E7",
          800: "#E6EAEF",
          900: "#F4F6F9",
          950: "#FFFFFF",
        },
      },
      // Variables inyectadas por next/font en layout.tsx — auto-hospedadas,
      // sin @import bloqueante ni parpadeo de fuente (FOUT). "JetBrains
      // Mono" se usa deliberadamente para todo dato de trazabilidad (UUIDs,
      // citas normativas, timestamps): una tipografía tabular de ingeniero,
      // no decorativa — cada carácter ocupa el mismo ancho, así que un
      // uuid_trazabilidad o un código NTC se lee sin ambigüedad visual.
      // "display" (Fraunces) se usa solo en la landing/hero: un serif con
      // carácter editorial que le da autoridad institucional al titular,
      // en contraste deliberado con Inter (cuerpo) y JetBrains Mono (datos).
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
        display: ["var(--font-display)", "Georgia", "serif"],
      },
    },
  },
  plugins: [],
};

export default config;
