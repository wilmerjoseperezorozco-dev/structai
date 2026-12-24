import datos from "@/data/magnitudes.json";

/** Copia de `simbolos.json` del paquete contrato-motor (#1531). Una prueba de Python falla si deja de ser igual. */
export interface Magnitud { clave: string; nombre: string; simbolo: string; formas: string[]; unidad: string }
export const MAGNITUDES: Magnitud[] = [...datos].sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));

const HABLADO: Record<string, string> = {
  α: "alfa", β: "beta", γ: "gamma", δ: "delta", ε: "épsilon", μ: "mu", ν: "nu", ξ: "xi", ρ: "ro", σ: "sigma", τ: "tau", φ: "fi",
  Δ: "delta mayúscula", Ø: "diámetro", "′": "prima", "₀": "cero", "₆": "seis",
};

/** Cómo se dice un símbolo. Los lectores de pantalla saltan o deletrean mal las letras griegas y la prima. */
export function hablado(simbolo: string): string {
  if (simbolo === "N₆₀") return "N sesenta";
  return simbolo.split(/([^A-Za-z0-9])/).filter(Boolean).map((t) => HABLADO[t] ?? t).join(" ");
}

/** Nombre accesible: contiene lo que se ve (WCAG 2.5.3) y además cómo se pronuncia. */
export function etiqueta(m: Magnitud): string {
  const voz = hablado(m.simbolo);
  return `${m.nombre}, símbolo ${m.simbolo}${voz === m.simbolo ? "" : ` (${voz})`}${m.unidad === "-" ? "" : `, ${m.unidad}`}`;
}

const plano = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export function filtrar(busqueda: string): Magnitud[] {
  const exacto = busqueda.trim();
  const q = plano(exacto);
  if (!q) return MAGNITUDES;
  // Primero lo que coincide por símbolo o por como suena; después, por el nombre.
  const porSimbolo = (m: Magnitud) => [m.simbolo, ...m.formas].some((s) => s === exacto || plano(s).startsWith(q)) || plano(hablado(m.simbolo)).split(" ").includes(q);
  return [...MAGNITUDES.filter(porSimbolo), ...MAGNITUDES.filter((m) => !porSimbolo(m) && plano(m.nombre).includes(q))];
}

/** Inserta «nombre símbolo» donde está el cursor. Escribe los dos: la búsqueda acertó más así que con el símbolo solo. */
export function insertar(texto: string, inicio: number, fin: number, m: Magnitud): { texto: string; cursor: number } {
  const antes = texto.slice(0, inicio), despues = texto.slice(fin);
  const pieza = `${antes && !/\s$/.test(antes) ? " " : ""}${m.nombre} ${m.simbolo}${despues && /^[\s,.;:?!)]/.test(despues) ? "" : " "}`;
  return { texto: antes + pieza + despues, cursor: antes.length + pieza.length };
}

/** Oculto por defecto: no se muestra hasta probarlo con al menos cinco usuarios reales (S6 de #1531). */
export const tecladoVisible = (bandera: string | undefined) => bandera === "1";
