import { escaparHtml } from "@/lib/escapar-html";

export const TIPOS = {
  actividad: "Actividad", clima: "Clima", personal: "Personal y equipo", ensayo: "Ensayo o muestra", material: "Material", novedad: "Novedad", pendiente: "Pendiente",
} as const;
export type Tipo = keyof typeof TIPOS;
export interface Renglon { tipo: Tipo; texto: string; por_voz: boolean; fotos?: string[]; /** Solo en el borrador. */ clave?: string }
export interface Nota extends Renglon { id: string; obra: string; fecha: string; creada_en: string; editada_en: string | null }

// Reglas fijas, en orden de prioridad. Solo proponen el tipo: el ingeniero lo cambia. No hay IA que reescriba lo dictado.
const REGLAS: [Tipo, RegExp][] = [
  ["pendiente", /\b(pendientes?|falta|faltan|por hacer|mañana|recordar|solicitar|queda por)\b/],
  ["novedad", /\b(accidente|incidente|problema|daño|fisuras?|grietas?|rechaz\w+|retras\w+|suspend\w+|demora|no conform\w+)\b/],
  ["ensayo", /\b(cilindros?|asentamiento|slump|ensayos?|muestras?|laboratorio|densidad|proctor|nucleos?|probetas?)\b/],
  ["clima", /\b(llov\w+|lluvia|llovizna|aguacero|soleado|sol|nublado|clima|viento|temperatura|tormenta)\b/],
  ["material", /\b(lleg(o|aron)|recib\w+|entrega\w*|remision|pedido|bultos?|mixer|proveedor)\b/],
  ["personal", /\b(oficiales?|ayudantes?|cuadrillas?|obreros?|maestros?|personal|trabajadores|retroexcavadora|equipo|grua)\b/],
];

export function tipoProbable(texto: string): Tipo {
  const t = texto.toLowerCase().normalize("NFD").replace(/n\u0303/g, "ñ").replace(/[\u0300-\u036f]/g, "");
  return REGLAS.find(([, r]) => r.test(t))?.[0] ?? "actividad";
}

/** Una frase por renglón. El punto de un decimal o de una abreviatura con número no corta. */
export function ordenar(dictado: string): Renglon[] {
  return dictado.split(/(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])/).map((f) => f.trim()).filter(Boolean)
    // Una frase más larga que lo que admite una nota se reparte por palabras: nada de lo dictado se pierde.
    .flatMap((f) => f.match(/\S[\s\S]{0,1999}(?=\s|$)|\S{1,2000}/g) ?? [])
    .map((texto) => ({ tipo: tipoProbable(texto), texto: texto.trim(), por_voz: true }));
}

/** Cifras con su unidad: lo que un dictado puede oír mal y cambia el sentido técnico. */
const UNIDAD = "(?:MPa|kPa|Pa|psi|kN|kgf?|N|t|L|cm[23²³]?|mm[2²]?|m[23²³]?|horas?|h|días?|min|s|pulgadas?)";
const CIFRA = new RegExp(`(?:(?<![\\p{L}\\d])[-+−])?\\d+(?:[.,/]\\d+)*(?:\\s?(?:%|°C|${UNIDAD}(?:[/·]${UNIDAD})?)(?![\\p{L}\\d]))?`, "giu");
export function cifras(texto: string): string[] {
  return Array.from(new Set(texto.match(CIFRA) ?? []));
}

export const hoy = () => new Date().toLocaleDateString("sv-SE", { timeZone: "America/Bogota" }); // AAAA-MM-DD en la hora de Colombia
export const fechaLarga = (f: string) => new Date(`${f}T12:00:00`).toLocaleDateString("es-CO", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
const hora = (x: string) => new Date(x).toLocaleString("es-CO", { timeZone: "America/Bogota", dateStyle: "short", timeStyle: "short" });

export function porFecha(notas: Nota[]): [string, Nota[]][] {
  const m = new Map<string, Nota[]>();
  for (const n of notas) m.set(n.fecha, [...(m.get(n.fecha) ?? []), n]);
  return Array.from(m).sort(([a], [b]) => (a < b ? 1 : -1));
}

/** `fotos`: enlace de cada foto por su id. Una foto sin enlace se anuncia, para que la hoja no parezca completa. */
export function bitacoraHtml(obra: string, notas: Nota[], fotos: Record<string, string> = {}): string {
  const e = escaparHtml;
  const dias = porFecha(notas).reverse().map(([f, ns]) => `<h2>${e(fechaLarga(f))}</h2><table><thead><tr><th>Tipo</th><th>Anotación</th><th>Registro</th></tr></thead><tbody>${
    ns.map((n) => `<tr><td>${e(TIPOS[n.tipo])}</td><td>${e(n.texto)}${(n.fotos ?? []).map((f) => (fotos[f] ? `<img src="${e(fotos[f])}" alt="">` : "<br>[Foto no disponible]")).join("")}</td><td>${e(hora(n.creada_en))}${n.editada_en ? `<br>Editada ${e(hora(n.editada_en))}` : ""}</td></tr>`).join("")}</tbody></table>`).join("");
  return `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Bitácora de obra: ${e(obra)}</title><style>
    @page{size:letter;margin:18mm 16mm}body{font:10pt/1.45 Inter,Arial,sans-serif;color:#14181D}h1{font-size:20pt;margin:0;color:#13294B}
    h2{font-size:12pt;color:#13294B;margin:16pt 0 4pt;break-after:avoid}table{width:100%;border-collapse:collapse;font-size:9pt}td:first-child{width:24mm}td:last-child{width:34mm}
    th{text-align:left;background:#EEF2F8;-webkit-print-color-adjust:exact;print-color-adjust:exact}th,td{border:.5pt solid #B8C0CA;padding:3pt 4pt;vertical-align:top}tr{break-inside:avoid}img{display:block;max-width:100%;max-height:75mm;margin-top:4pt}
  </style></head><body><h1>Bitácora de obra</h1><p><b>${e(obra)}</b></p>
    <p>Notas tomadas con StructAI. Apoyan el registro escrito de la obra; no reemplazan los documentos que exige la NSR-10 (I.2.2.1) ni la firma del responsable.</p>
    ${dias}<p style="margin-top:28pt">Nombre: ______________________________&emsp;Matrícula profesional: ____________________</p><p style="margin-top:18pt">Firma: ______________________________</p></body></html>`;
}
