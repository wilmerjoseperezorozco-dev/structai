import { ImageResponse } from "next/og";

// Imagen de 1200×630 para WhatsApp, LinkedIn, X y Google. Antes se usaba el ícono cuadrado de 512 px, que las redes
// recortan o muestran diminuto. Se genera en la compilación: no depende de archivos externos.
export const alt = "StructAI — RVI + DVT: Razonamiento Verificable de Ingeniería y Descubrimiento Verificable del Territorio";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Imagen() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between",
          padding: "72px 80px", background: "#FFFFFF", color: "#0B1A30",
          backgroundImage: "linear-gradient(rgba(19,41,75,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(19,41,75,0.06) 1px, transparent 1px)",
          backgroundSize: "40px 40px",
        }}
      >
        <div style={{ display: "flex", fontSize: 34, color: "#C25A12", letterSpacing: 2 }}>STRUCTAI</div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 96, fontWeight: 700, lineHeight: 1, color: "#13294B" }}>RVI + DVT</div>
          <div style={{ fontSize: 32, marginTop: 28, color: "#3C444E" }}>
            Razonamiento Verificable de Ingeniería · Descubrimiento Verificable del Territorio
          </div>
        </div>
        <div style={{ display: "flex", fontSize: 26, color: "#3C444E" }}>
          El lenguaje propone, la ecuación verifica, el ingeniero firma.
        </div>
      </div>
    ),
    size,
  );
}
