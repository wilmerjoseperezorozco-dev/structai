import { diametro, type ModeloEdificio } from "@/components/portada/edificio";

/**
 * Plano DXF del diseñador (#210): plantas, elevaciones y secciones con el refuerzo que devolvió el motor. Todo en milímetros y a
 * tamaño real. Formato R12 (AC1009), el que abre cualquier CAD. Las capas de concreto y acero son las de
 * packages/cartografia/data/catalogo_capas.json. No agrega nada que el motor no haya dado: ni ganchos, ni traslapos, ni anclajes.
 */

type Punto = [number, number];
const CAPAS: [string, number, string][] = [
  ["ESTR-COLUMNA", 1, "CONTINUOUS"], ["ESTR-VIGA", 3, "CONTINUOUS"], ["ESTR-REFUERZO", 1, "CONTINUOUS"],
  ["ESTR-EJE", 8, "CENTRO"], ["ESTR-COTA", 4, "CONTINUOUS"], ["ESTR-TEXTO", 7, "CONTINUOUS"],
];
export const AVISO_DXF = "PREDISEÑO: no apto para construir sin la revisión y la firma del ingeniero responsable.";

// R12 no conoce UTF-8: lo que no es ASCII va como \U+XXXX, que los CAD interpretan.
const texto = (s: string) => s.replace(/[\r\n]+/g, " ").replace(/%%/g, "%").replace(/[^\x20-\x7e]/g, (c) => `\\U+${c.charCodeAt(0).toString(16).toUpperCase().padStart(4, "0")}`);
const n = (x: number) => String(Math.round(x * 1000) / 1000);
const mm = (x: number) => String(Math.round(x));
const acumular = (ls: number[]) => ls.reduce<number[]>((a, l) => [...a, a[a.length - 1] + l * 1000], [0]);
const repartir = (cuantas: number, a: number) => Array.from({ length: cuantas }, (_, i) => (cuantas === 1 ? 0 : -a + (2 * a * i) / (cuantas - 1)));
const LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

class Dibujo {
  private e: string[] = [];
  private par(...xs: [number, string][]) { for (const [c, v] of xs) this.e.push(String(c), v); }
  linea([x1, y1]: Punto, [x2, y2]: Punto, capa: string) {
    this.par([0, "LINE"], [8, capa], [10, n(x1)], [20, n(y1)], [30, "0"], [11, n(x2)], [21, n(y2)], [31, "0"]);
  }
  circulo([x, y]: Punto, r: number, capa: string) { this.par([0, "CIRCLE"], [8, capa], [10, n(x)], [20, n(y)], [30, "0"], [40, n(r)]); }
  rect(x: number, y: number, w: number, h: number, capa: string) {
    this.par([0, "POLYLINE"], [8, capa], [66, "1"], [10, "0"], [20, "0"], [30, "0"], [70, "1"]);
    for (const [a, b] of [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]) this.par([0, "VERTEX"], [8, capa], [10, n(a)], [20, n(b)], [30, "0"]);
    this.par([0, "SEQEND"], [8, capa]);
  }
  texto([x, y]: Punto, alto: number, s: string, centrado = false, giro = 0) {
    this.par([0, "TEXT"], [8, "ESTR-TEXTO"], [10, n(x)], [20, n(y)], [30, "0"], [40, n(alto)], [1, texto(s)], [50, n(giro)]);
    if (centrado) this.par([72, "1"], [11, n(x)], [21, n(y)], [31, "0"]);
  }
  /** Cota dibujada con líneas: distancia entre dos puntos de una misma horizontal o vertical. */
  cota(a: Punto, b: Punto, alto: number) {
    const vertical = a[0] === b[0];
    this.linea(a, b, "ESTR-COTA");
    for (const [x, y] of [a, b]) this.linea([x - alto / 2, y - alto / 2], [x + alto / 2, y + alto / 2], "ESTR-COTA");
    const [cx, cy] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    this.texto(vertical ? [cx - alto * 0.5, cy] : [cx, cy + alto * 0.5], alto, mm(Math.hypot(b[0] - a[0], b[1] - a[1])), true, vertical ? 90 : 0);
  }
  eje(a: Punto, b: Punto, nombre: string) {
    this.linea(a, b, "ESTR-EJE");
    const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
    const l = Math.hypot(dx, dy);
    const c: Punto = [a[0] - (dx / l) * 300, a[1] - (dy / l) * 300];
    this.circulo(c, 300, "ESTR-EJE");
    this.texto([c[0], c[1] - 110], 220, nombre, true);
  }
  archivo(): string {
    const capas = CAPAS.flatMap(([nombre, color, tipo]) => ["0", "LAYER", "2", nombre, "70", "0", "62", String(color), "6", tipo]);
    return [
      "0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC",
      "0", "SECTION", "2", "TABLES",
      "0", "TABLE", "2", "LTYPE", "70", "2",
      "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid line", "72", "65", "73", "0", "40", "0",
      "0", "LTYPE", "2", "CENTRO", "70", "0", "3", "Eje", "72", "65", "73", "4", "40", "700", "49", "450", "49", "-100", "49", "50", "49", "-100",
      "0", "ENDTAB",
      "0", "TABLE", "2", "LAYER", "70", String(CAPAS.length), ...capas, "0", "ENDTAB",
      "0", "TABLE", "2", "STYLE", "70", "1", "0", "STYLE", "2", "STANDARD", "70", "0", "40", "0", "41", "1", "50", "0", "71", "0", "42", "200", "3", "txt", "4", "", "0", "ENDTAB",
      "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES", ...this.e, "0", "ENDSEC", "0", "EOF", "",
    ].join("\r\n");
  }
}

/** Pisos seguidos con las mismas secciones: comparten planta. */
function plantas(m: ModeloEdificio): [number, number][] {
  const clave = (i: number) => [m.columnas[i].cx, m.columnas[i].cy, m.vigas[i].b, m.vigas[i].h].join();
  const out: [number, number][] = [];
  m.columnas.forEach((_, i) => {
    if (i && clave(i) === clave(i - 1)) out[out.length - 1][1] = i;
    else out.push([i, i]);
  });
  return out;
}

/** Separación de los estribos. Sin zona de confinamiento, o con una sola separación, no se habla de extremos y centro. */
const estribos = (e: { estribo: string; s_extremos: number; s_centro: number }, zona: string | null): string[] =>
  zona === null || e.s_extremos === e.s_centro
    ? [`Estribo No. ${e.estribo}: cada ${mm(e.s_centro)} mm`]
    : [`Estribo No. ${e.estribo}: cada ${mm(e.s_extremos)} mm ${zona}`, `de cada extremo y cada ${mm(e.s_centro)} mm en el centro`];

const rango = (a: number, b: number) => (a === b ? `piso ${a + 1}` : `pisos ${a + 1} a ${b + 1}`);

const partir = (texto: string, ancho: number): string[] =>
  texto.split(/\s+/).reduce<string[]>((ls, p) => {
    const ultimo = ls[ls.length - 1];
    if (ultimo !== undefined && ultimo.length + p.length < ancho) ls[ls.length - 1] = `${ultimo} ${p}`;
    else ls.push(p);
    return ls;
  }, []);

/** Lanza un error si alguna pieza no tiene refuerzo: un plano sin él parecería completo. */
export function edificioDxf(m: ModeloEdificio, nombre: string, lugar: string, avisos: string[] = []): string {
  if (![...m.columnas, ...m.vigas].every((e) => e.cumple)) throw new Error("Hay piezas sin un refuerzo que cumpla: corrige las secciones y vuelve a diseñar.");
  const d = new Dibujo();
  const [xs, ys, zs] = [acumular(m.luces_x), acumular(m.luces_y), acumular(m.alturas)];
  const [lx, ly, lz] = [xs, ys, zs].map((v) => v[v.length - 1]);

  // Fila de abajo: plantas.
  plantas(m).forEach(([a, b], k) => {
    const x0 = k * (lx + 6000);
    const [c, v] = [m.columnas[a], m.vigas[a]];
    xs.forEach((x, i) => d.eje([x0 + x, -1800], [x0 + x, ly + 900], LETRAS[i]));
    ys.forEach((y, i) => d.eje([x0 - 1800, y], [x0 + lx + 900, y], String(i + 1)));
    for (const x of xs) for (const y of ys) d.rect(x0 + x - c.cx / 2, y - c.cy / 2, c.cx, c.cy, "ESTR-COLUMNA");
    for (const y of ys) for (let i = 1; i < xs.length; i++) for (const s of [-1, 1])
      d.linea([x0 + xs[i - 1] + c.cx / 2, y + (s * v.b) / 2], [x0 + xs[i] - c.cx / 2, y + (s * v.b) / 2], "ESTR-VIGA");
    for (const x of xs) for (let j = 1; j < ys.length; j++) for (const s of [-1, 1])
      d.linea([x0 + x + (s * v.b) / 2, ys[j - 1] + c.cy / 2], [x0 + x + (s * v.b) / 2, ys[j] - c.cy / 2], "ESTR-VIGA");
    for (let i = 1; i < xs.length; i++) d.cota([x0 + xs[i - 1], -1300], [x0 + xs[i], -1300], 180);
    for (let j = 1; j < ys.length; j++) d.cota([x0 - 1300, ys[j - 1]], [x0 - 1300, ys[j]], 180);
    d.texto([x0, -3300], 300, `PLANTA, ${rango(a, b)}`);
    d.texto([x0, -3750], 200, `Columnas ${mm(c.cx)} x ${mm(c.cy)} mm. Vigas ${mm(v.b)} x ${mm(v.h)} mm.`);
  });

  // Encima: elevaciones de los pórticos en X y en Y.
  const y0 = ly + 4500;
  ([["X", xs, 0], ["Y", ys, lx + 6000]] as [string, number[], number][]).forEach(([dir, ejes, x0]) => {
    const ancho = ejes[ejes.length - 1];
    ejes.forEach((x, i) => d.eje([x0 + x, y0 - 700], [x0 + x, y0 + lz + 500], dir === "X" ? LETRAS[i] : String(i + 1)));
    d.linea([x0 - 900, y0], [x0 + ancho + 900, y0], "ESTR-EJE");
    m.columnas.forEach((c, p) => {
      const [v, w] = [m.vigas[p], dir === "X" ? c.cx : c.cy];
      for (const x of ejes) for (const s of [-1, 1]) d.linea([x0 + x + (s * w) / 2, y0 + zs[p]], [x0 + x + (s * w) / 2, y0 + zs[p + 1]], "ESTR-COLUMNA");
      for (let i = 1; i < ejes.length; i++) for (const z of [zs[p + 1], zs[p + 1] - v.h])
        d.linea([x0 + ejes[i - 1] + w / 2, y0 + z], [x0 + ejes[i] - w / 2, y0 + z], "ESTR-VIGA");
      for (const x of ejes) d.linea([x0 + x - w / 2, y0 + zs[p + 1]], [x0 + x + w / 2, y0 + zs[p + 1]], "ESTR-COLUMNA");
      d.cota([x0 - 1300, y0 + zs[p]], [x0 - 1300, y0 + zs[p + 1]], 180);
    });
    d.texto([x0, y0 - 2000], 300, `ELEVACIÓN, pórticos en ${dir}`);
  });

  // Arriba: una sección de columna y una de viga por piso, a tamaño real.
  const y1 = y0 + lz + 4500;
  const paso = Math.max(...m.columnas.map((c) => c.cx), ...m.vigas.map((v) => v.b)) + 900;
  const fila = Math.max(...m.columnas.map((c) => c.cy), ...m.vigas.map((v) => v.h)) + 700;
  const seccion = (x: number, y: number, b: number, h: number, capa: string, estribo: string, barra: string, sitios: (u: number, v: number) => Punto[]) => {
    const [de, db, r] = [diametro(estribo) * 1000, diametro(barra) * 1000, m.recubrimiento_mm];
    d.rect(x, y, b, h, capa);
    d.rect(x + r, y + r, b - 2 * r, h - 2 * r, "ESTR-REFUERZO");
    d.rect(x + r + de, y + r + de, b - 2 * (r + de), h - 2 * (r + de), "ESTR-REFUERZO");
    const puntos = sitios(b / 2 - r - de - db / 2, h / 2 - r - de - db / 2);
    for (const [u, w] of puntos) d.circulo([x + b / 2 + u, y + h / 2 + w], db / 2, "ESTR-REFUERZO");
    d.cota([x, y - 60], [x + b, y - 60], 25);
    d.cota([x - 60, y], [x - 60, y + h], 25);
  };
  const rotulo = (x: number, y: number, ls: string[]) => ls.forEach((l, i) => d.texto([x, y - 130 - i * 45], i ? 25 : 32, l));
  m.columnas.forEach((c, p) => {
    const v = m.vigas[p];
    const x = p * paso;
    const en = repartir(c.por_cara, 1);
    seccion(x, y1, c.cx, c.cy, "ESTR-COLUMNA", c.estribo, c.barra, (bu, bv) =>
      en.flatMap((i) => en.filter((j) => Math.abs(i) === 1 || Math.abs(j) === 1).map((j): Punto => [i * bu, j * bv])));
    rotulo(x, y1, [`COLUMNA, piso ${p + 1}`, `${c.barras} barras No. ${c.barra}`, ...estribos(c, c.lo > 0 ? `en ${mm(c.lo)} mm` : null)]);
    seccion(x, y1 + fila, v.b, v.h, "ESTR-VIGA", v.estribo, v.barra, (bu, bv) =>
      [...repartir(v.superiores, bu).map((u): Punto => [u, bv]), ...repartir(v.inferiores, bu).map((u): Punto => [u, -bv])]);
    rotulo(x, y1 + fila, [`VIGA, nivel ${p + 1}`, `Arriba ${v.superiores} No. ${v.barra}, abajo ${v.inferiores} No. ${v.barra}`, ...estribos(v, "cerca")]);
  });

  const y2 = y1 + 2 * fila + 1200;
  [nombre || "Edificio", lugar, "Unidades: milímetros. Todo está a tamaño real.", AVISO_DXF,
   "El refuerzo no incluye ganchos, traslapos ni anclajes. Losas y cimentación no están diseñadas.", `Recubrimiento supuesto ${mm(m.recubrimiento_mm)} mm al estribo. Generado con StructAI.`,
  ].forEach((l, i) => d.texto([0, y2 - i * 330], i ? 200 : 300, l));
  // Los avisos del motor van en el plano, encima del rótulo (#210).
  const renglones = avisos.flatMap((a) => partir(`- ${a}`, 110));
  [...(renglones.length ? ["ADVERTENCIAS DEL MOTOR"] : []), ...renglones].reverse().forEach((l, i) => d.texto([0, y2 + 900 + i * 330], 200, l));
  return d.archivo();
}

export function descargarDxf(contenido: string, nombre: string): void {
  const limpio = nombre.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^\w-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) || "edificio";
  const url = URL.createObjectURL(new Blob([contenido], { type: "application/dxf" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `${limpio}.dxf`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
