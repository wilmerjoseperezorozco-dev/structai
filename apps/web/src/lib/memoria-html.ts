import { escaparHtml } from "@/lib/escapar-html";
import { cantidadesCompletas, type Diseno, type LineaMemoria } from "@/lib/edificio-api";
import { comparar } from "@/lib/informe";
import { filasDeSupuestos } from "@/lib/supuestos";

/** Memoria de cálculo del motor como documento para imprimir o guardar en PDF (#210). Todo el texto se escapa: el nombre del
 * proyecto lo escribe el usuario. */

const esc = escaparHtml;
const num = (x: number) => x.toLocaleString("es-CO", { maximumFractionDigits: Math.abs(x) < 1 ? 4 : 2 });
const valor = (x: unknown) => esc(typeof x === "number" ? num(x) : typeof x === "object" && x ? JSON.stringify(x) : x);

/** Con más decimales si hacen falta: 1,001 contra 1 no puede leerse «1 y 1» (#826). */
const par = (demanda: number, capacidad: number, unidad: string) => {
  const u = ` ${esc(unidad)}`;
  if (demanda === capacidad || num(demanda) !== num(capacidad)) return [num(demanda) + u, num(capacidad) + u];
  const c = comparar(demanda, capacidad, "maximo", "");
  return [c.valor + u, c.limite.replace("≤ ", "") + u];
};

const tabla = (cabeza: string[], filas: string[][]) =>
  `<table><thead><tr>${cabeza.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${filas.map((f) => `<tr>${f.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
const lineas = (ls: LineaMemoria[]) =>
  tabla(["Concepto", "Valor", "Ecuación", "Referencia", "Origen"],
    ls.map((l) => [esc(l.concepto), `${valor(l.valor)} ${esc(l.unidad)}`, esc(l.ecuacion), esc(l.referencia), esc(l.estado)]));
const lista = (xs: string[]) => `<ul>${xs.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;

export function memoriaHtml(nombre: string, lugar: string, d: Diseno, imagen: string | null): string {
  const supuestos = filasDeSupuestos(d).map((s) => `${s.etiqueta}: ${s.valor.replace(/^Sin dato: /, "")}`);
  const { memoria: m, cantidades: q, deriva, cumple, fallas } = d.valor;
  // Los avisos de la respuesta y los de la memoria, sin repetir: el papel no puede callar lo que dice la pantalla (#1202).
  const avisos = [...new Set([...m.advertencias, ...d.advertencias])];
  const resultado = cumple ? "Vigas, columnas y deriva cumplen lo que el motor verifica." : "<b>El edificio no cumple.</b>";
  const usoDeriva = deriva.cumple === null ? "Deriva: <b>no evaluada</b>, la estructura es potencialmente inestable." : `Deriva: ${num(deriva.uso_max * 100)} % del límite.`;
  const diseno = m.diseno.map((e) => `
    <h3>${esc(e.grupo)}: ${esc(e.seccion)}, ${e.cantidad} ${e.cantidad === 1 ? "elemento" : "elementos"}</h3>
    <p>${Object.entries(e.refuerzo).map(([k, v]) => `${esc(k)}: ${valor(v)}`).join("; ")}</p>
    ${tabla(["Verificación", "Demanda", "Capacidad", "NSR-10", "Cumple"], e.verificaciones.map((v) => [
      esc(v.nombre), ...par(v.demanda, v.capacidad, v.unidad), esc(v.referencia), v.cumple ? "Sí" : "<b>No</b>"]))}`).join("");
  return `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Memoria de cálculo: ${esc(nombre)}</title><style>
    @page{size:letter;margin:18mm 16mm}body{font:10pt/1.45 Inter,Arial,sans-serif;color:#14181D}h1{font-size:20pt;margin:0;color:#13294B}
    h2{font-size:13pt;color:#13294B;margin:18pt 0 6pt;border-bottom:1pt solid #13294B;padding-bottom:2pt}h3{font-size:10.5pt;margin:12pt 0 2pt}
    h2,h3{break-after:avoid}p{margin:3pt 0}table{width:100%;border-collapse:collapse;margin:4pt 0 8pt;font-size:8.5pt}
    th{text-align:left;background:#EEF2F8;-webkit-print-color-adjust:exact;print-color-adjust:exact}th,td{border:.5pt solid #B8C0CA;padding:2.5pt 4pt;vertical-align:top}
    tr{break-inside:avoid}li{margin:2pt 0}img{display:block;max-width:100%;max-height:85mm;margin:8pt auto}.aviso{border:1pt solid #B4530C;padding:6pt 8pt;margin:10pt 0}
  </style></head><body>
    <h1>Memoria de cálculo</h1><p><b>${esc(nombre)}</b>, ${esc(lugar)}</p>
    <p>Generada por StructAI el ${esc(new Date(m.generado).toLocaleString("es-CO", { timeZone: "America/Bogota", dateStyle: "long", timeStyle: "short" })).replace(/\.$/, "")}. Motor ${esc(m.motor)}.</p>
    <div class="aviso">${esc(m.aviso)}</div>${imagen ? `<img src="${imagen}" alt="Vista del edificio">` : ""}
    <h2>Resultado</h2><p>${resultado} ${usoDeriva}</p>
    ${fallas.length ? lista(fallas) : ""}
    ${cantidadesCompletas(d) ? tabla(["Concreto", "Acero", "Encofrado", "Material (solo vigas y columnas)", "CO₂ equivalente"], [[`${num(q.concreto_m3)} m³`, `${num(q.acero_kg)} kg`, `${num(q.encofrado_m2)} m²`, `$ ${num(Math.round(q.costo_cop))}`, `${num(q.co2_kg)} kg`]]) : "<p>Sin cantidades: hay piezas sin un diseño que cumpla.</p>"}
    <h2>Datos de entrada</h2>${lineas(m.datos_entrada)}<h2>Cargas</h2>${lineas(m.cargas)}<h2>Modelación</h2>${lineas(m.modelacion)}
    <h2>Diseño de los elementos</h2>${diseno}
    <h2>Lo que esta memoria no verifica</h2>${lista(m.no_verifica)}
    ${supuestos.length ? `<h2>Datos que faltaron</h2>${lista(supuestos)}` : ""}
    ${avisos.length ? `<h2>Advertencias</h2>${lista(avisos)}` : ""}
    <h2>Responsable del diseño</h2><p style="margin-top:28pt">Nombre: ______________________________&emsp;Matrícula profesional: ____________________</p><p style="margin-top:18pt">Firma: ______________________________</p>
  </body></html>`;
}

/** Abre el diálogo de impresión del navegador, donde se elige impresora o «Guardar como PDF». */
export function imprimir(html: string): void {
  document.getElementById("memoria-imprimir")?.remove();
  const marco = document.createElement("iframe");
  marco.id = "memoria-imprimir";
  marco.title = "Memoria de cálculo";
  marco.style.cssText = "position:fixed;width:0;height:0;border:0;visibility:hidden";
  marco.srcdoc = html;
  marco.onload = () => marco.contentWindow?.print();
  document.body.appendChild(marco);
}
