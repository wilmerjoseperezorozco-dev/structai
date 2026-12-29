import { conProductos } from "./productos";

/** Texto para leer en voz alta: sin tablas, código, enlaces ni signos de Markdown. */
export function textoHablado(markdown: string): string {
  return conProductos(markdown)
    .replace(/```[\s\S]*?```/g, " ")
    .split("\n").filter((l) => !/^\s*\|/.test(l)).join("\n")
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/^\s*(#{1,6}|[-*+]|>)\s+/gm, "")
    .replace(/\s*×\s*|(?<=[\p{L}\d)\]]) \* (?=[\p{L}\d(])/gu, " por ")
    .replace(/[*_`]/g, "")
    .replace(/\s*\n+\s*/g, ". ")
    .replace(/([.:;!?])\.\s/g, "$1 ")
    .trim();
}
