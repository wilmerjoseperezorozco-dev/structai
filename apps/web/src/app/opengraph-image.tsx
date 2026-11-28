import { ImageResponse } from "next/og";

// Imagen de 1200×630 para WhatsApp, LinkedIn, X y Google. Antes se usaba el ícono cuadrado de 512 px, que las redes
// recortan o muestran diminuto. Se genera en la compilación: no depende de archivos externos.
export const alt = "StructAI — Cálculos con trazabilidad normativa para ingeniería civil en Colombia";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Imagen() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "space-between",
          padding: "72px 80px", background: "#0A0E14", color: "#E9ECF2",
          backgroundImage: "linear-gradient(rgba(217,154,63,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(217,154,63,0.08) 1px, transparent 1px)",
          backgroundSize: "40px 40px",
        }}
      >
        <div style={{ display: "flex", fontSize: 34, color: "#D99A3F", letterSpacing: 2 }}>STRUCTAI</div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 68, fontWeight: 700, lineHeight: 1.1 }}>Cálculos con trazabilidad normativa</div>
          <div style={{ fontSize: 32, marginTop: 28, color: "#7B879E" }}>
            NSR-10 · Resolución 0330 · NTC · INVIAS — cada resultado con ecuación, unidades, supuestos y cita exacta
          </div>
        </div>
        <div style={{ display: "flex", fontSize: 26, color: "#7B879E" }}>
          Apoyo al diseño para ingeniería civil en Colombia · orienta y no autoriza
        </div>
      </div>
    ),
    size,
  );
}
