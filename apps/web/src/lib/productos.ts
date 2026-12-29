/**
 * El modelo escribe productos como «0.1*N» y «Cu*Ta». Dos de esos asteriscos en un párrafo son cursiva para Markdown:
 * se borraban y «0.1*5» se leía «0.15» (visto en producción el 2026-12-28). Aquí pasan a «×», menos dentro de código.
 */
const PRODUCTO = /(?<=[\p{L}\d)\]])\*(?=[\p{L}\d(])/gu;
const CODIGO = /(```[\s\S]*?```|`[^`\n]*`)/;

export const conProductos = (markdown: string): string =>
  markdown.split(CODIGO).map((t, i) => (i % 2 ? t : t.replace(PRODUCTO, "×"))).join("");
