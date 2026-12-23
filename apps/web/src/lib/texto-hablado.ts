/** Texto para leer en voz alta: sin tablas, código, enlaces ni signos de Markdown. */
export function textoHablado(markdown: string): string {
  return markdown
    .replace(/```[\s\S]*?```/g, " ")
    .split("\n").filter((l) => !/^\s*\|/.test(l)).join("\n")
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/^\s*(#{1,6}|[-*+]|>)\s+/gm, "")
    .replace(/[*_`]/g, "")
    .replace(/\s*\n+\s*/g, ". ")
    .replace(/([.:;!?])\.\s/g, "$1 ")
    .trim();
}
