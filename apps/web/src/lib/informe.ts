import type { ReactNode } from "react";
import { escaparHtml } from "@/lib/escapar-html";

/** Resultado de un motor listo para leer: lo pinta `VistaInforme` y lo imprime `informeHtml`. */
export interface Informe {
  /** Ausente en los cálculos que no verifican nada, como una conversión de volumen. */
  estado?: "cumple" | "no_cumple" | "sin_verificar";
  /** La respuesta en una línea: qué construir. */
  titular: string;
  /** Qué falta cuando el estado es «sin verificar». */
  falta?: string;
  cifras: { nombre: string; valor: string }[];
  dibujo?: ReactNode;
  verificaciones: FilaVerificacion[];
  tablas: { titulo: string; cabeza: string[]; filas: string[][] }[];
  advertencias: string[];
  supuestos: string[];
  norma: string;
  aviso: string;
}

export interface FilaVerificacion {
  nombre: string;
  norma: string;
  valor: string;
  limite: string;
  cumple: boolean;
}

/** Decimales según el tamaño: 0,325; 12,5; 1.218. */
export function cifra(x: number, unidad = ""): string {
  const a = Math.abs(x);
  const dec = a >= 100 ? 0 : a >= 10 ? 1 : a >= 1 ? 2 : 3;
  const n = Number.isFinite(x) ? x.toLocaleString("es-CO", { maximumFractionDigits: dec }) : "—";
  return unidad ? `${n} ${unidad}` : n;
}

/** Valor y límite de una verificación. Si al redondear se leen iguales y no lo son, se suben decimales: nunca «200 ≤ 200» en una que falla. */
export function comparar(v: number, limite: number, sentido: "minimo" | "maximo", unidad: string): { valor: string; limite: string } {
  const u = unidad && unidad !== "FS" && unidad !== "-" ? ` ${unidad}` : "";
  let a = cifra(v), b = cifra(limite);
  for (let d = 1; d <= 6 && a === b && v !== limite; d++) {
    const f = (x: number) => x.toLocaleString("es-CO", { minimumFractionDigits: d, maximumFractionDigits: d });
    a = f(v);
    b = f(limite);
  }
  if (a === b && v !== limite) [a, b] = [v, limite].map((x) => x.toLocaleString("es-CO", { maximumSignificantDigits: 17 }));
  return { valor: a + u, limite: `${sentido === "minimo" ? "≥" : "≤"} ${b}${u}` };
}

export const ESTADO = { cumple: "Cumple lo que se verificó", no_cumple: "No cumple", sin_verificar: "Falta una verificación" } as const;

const esc = escaparHtml;
const tabla = (cabeza: string[], filas: string[][]) =>
  `<table><thead><tr>${cabeza.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${filas.map((f) => `<tr>${f.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
const lista = (xs: string[]) => `<ul>${xs.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;

/** Memoria para imprimir o guardar en PDF. Todo texto se escapa; `svg` es el dibujo que ya está en la página. */
export function informeHtml(titulo: string, proyecto: string, datos: { etiqueta: string; valor: string }[], i: Informe, svg: string): string {
  return `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>${esc(titulo)}: ${esc(proyecto)}</title><style>
    @page{size:letter;margin:18mm 16mm}body{font:10pt/1.45 Inter,Arial,sans-serif;color:#14181D}h1{font-size:19pt;margin:0;color:#13294B}
    h2{font-size:12.5pt;color:#13294B;margin:16pt 0 6pt;border-bottom:1pt solid #13294B;padding-bottom:2pt;break-after:avoid}p{margin:3pt 0}
    table{width:100%;border-collapse:collapse;margin:4pt 0 8pt;font-size:8.5pt}th{text-align:left;background:#EEF2F8;-webkit-print-color-adjust:exact;print-color-adjust:exact}
    th,td{border:.5pt solid #B8C0CA;padding:2.5pt 4pt;vertical-align:top}tr{break-inside:avoid}li{margin:2pt 0}svg{display:block;width:100%;max-height:95mm;margin:8pt auto}
    .aviso{border:1pt solid #B4530C;padding:6pt 8pt;margin:10pt 0}.titular{font-size:13pt;font-weight:600}
  </style></head><body>
    <h1>${esc(titulo)}</h1><p><b>${esc(proyecto)}</b></p>
    <p>Generada por StructAI el ${esc(new Date().toLocaleString("es-CO", { timeZone: "America/Bogota", dateStyle: "long", timeStyle: "short" })).replace(/\.$/, "")}.</p>
    <div class="aviso">${esc(i.aviso)}</div>
    <h2>Resultado</h2><p class="titular">${esc(i.titular)}</p>${i.estado ? `<p><b>${esc(ESTADO[i.estado])}.</b> ${esc(i.falta ?? "")}</p>` : ""}${svg}
    ${tabla(["Dato", "Valor"], i.cifras.map((c) => [c.nombre, c.valor]))}
    <h2>Datos de entrada</h2>${tabla(["Dato", "Valor"], datos.map((d) => [d.etiqueta, d.valor]))}
    ${i.verificaciones.length ? `<h2>Verificaciones</h2>${tabla(["Verificación", "Valor", "Límite", "Norma", "Cumple"], i.verificaciones.map((v) => [v.nombre, v.valor, v.limite, v.norma, v.cumple ? "Sí" : "NO"]))}` : ""}
    ${i.tablas.map((t) => `<h2>${esc(t.titulo)}</h2>${tabla(t.cabeza, t.filas)}`).join("")}
    ${i.advertencias.length ? `<h2>Advertencias</h2>${lista(i.advertencias)}` : ""}
    <h2>Supuestos y límites</h2>${lista(i.supuestos)}<p>Referencia: ${esc(i.norma)}</p>
    <h2>Responsable del diseño</h2><p style="margin-top:28pt">Nombre: ______________________________&emsp;Matrícula profesional: ____________________</p><p style="margin-top:18pt">Firma: ______________________________</p>
  </body></html>`;
}
