"""Ingesta controlada de numerales #436 desde extracción privada ya cotejada.

Uso: python _ingest_huecos_436_lotes.py --lote B --dry-run
     python _ingest_huecos_436_lotes.py --lote B --apply --env <apps/api/.env>

`raw/436_extraccion_privada.json` y el PDF quedan ignorados por Git. Nunca
ingiere Título I desde 2010 ni símbolos H.2.0/H.3.0, tablas o figuras K.
Cada lote vuelve a consultar la base antes de escribir y verifica recuperación
real por RPC después del upsert.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw/436_extraccion_privada.json"
CAPITULOS = {
    "B": "NSR-10 Título B — Cargas",
    "H": "NSR-10 Título H — Estudios geotécnicos",
    "HNTC": "NSR-10 Título H — Estudios geotécnicos",
    "HSIMB": "NSR-10 Título H — Estudios geotécnicos",
    "K3": "NSR-10 Título K — Otros requisitos complementarios",
    "K42": "NSR-10 Título K — Otros requisitos complementarios",
    "K439": "NSR-10 Título K — Otros requisitos complementarios",
    "K439CHILD": "NSR-10 Título K — Otros requisitos complementarios",
}
OMITIR_FLAGS = {"nomenclatura_simbolos_cotejar_imagen", "tabla_cotejar_imagen", "figura_cotejar_imagen"}
APLAZADOS_MANUALES = {
    "K.4.3.9.4": "Rótulo padre sin cuerpo independiente",
    "K.4.3.9.10": "Rótulo y subnumeral K.4.3.9.10.1 unidos por errata tipográfica; separar visualmente",
}
CORRECCIONES_VISUALES = {
    "H.3.2.6": {"ady acentes": "adyacentes", "encontra do": "encontrado"},
    "H.2.6.1": {"liqui do": "liquido", "\n.\n": "\n", "█": ""},
    "K.3.7.2": {"otra s": "otras"},
    "K.3.8.4.1": {"edifici o": "edificio"},
    "K.4.2.8.1.2": {"result e": "resulte"},
    "K.4.2.8.2.2": {"fabr icarse": "fabricarse"},
    "K.4.2.8.3.1": {"edi ficación": "edificación"},
    "K.4.2.8.3.2": {"efec tos": "efectos", "in tervalo": "intervalo"},
    "K.4.2.8.3.3": {"s obre": "sobre", "par a": "para"},
    "K.4.2.8.3.4": {"as í": "así"},
    "K.4.2.8.3.5": {"flexibili dad": "flexibilidad", "desem peñarse": "desempeñarse"},
    "K.4.2.8.3.6": {"conl Capítulo": "con el Capítulo"},
    "K.4.3.9.1.1": {"tratami ento": "tratamiento", "coloc an": "colocan", "vi drio": "vidrio"},
    "K.4.3.9.1.6.2": {"situaci ones": "situaciones"},
    "K.4.3.9.2.1": {"pue rtas": "puertas", "divisionesplegables": "divisiones plegables",
                       "0.5 m 2": "0.5 m²", "C uando": "Cuando", "vidr io": "vidrio",
                       "c on marcos": "con marcos", "K.4 .3-2": "K.4.3-2"},
    "K.4.3.9.3.1.1": {"30 o\nal plano": "30°\nal plano", "ex cepción": "excepción"},
    "K.4.3.9.4.1": {"opac a": "opaca"},
    "K.4.3.9.5.3": {"Cuando el la vidriera": "Cuando la vidriera"},
    "K.4.3.9.8.1": {"espec ificadas": "especificadas", "tabla k.4.3-2": "tabla K.4.3-2"},
    "K.4.3.9.9.1": {"emplear á": "empleará"},
    "K.4.3.9.13": {"cuar tos": "cuartos"},
}


def _en_lote(numeral: str, lote: str) -> bool:
    return (
        (lote == "B" and numeral.startswith("B."))
        or (lote == "H" and numeral in {"H.2.5.1", "H.2.5.2", "H.3.2.6"})
        or (lote == "HNTC" and numeral == "H.2.6.1")
        or (lote == "HSIMB" and numeral in {"H.2.0", "H.3.0"})
        or (lote == "K3" and numeral.startswith("K.3."))
        or (lote == "K42" and numeral.startswith("K.4.2.8."))
        or (lote == "K439" and numeral.startswith("K.4.3.9."))
        or (lote == "K439CHILD" and numeral == "K.4.3.9.10.1")
    )


def _limpiar_paginacion(texto: str) -> str:
    lineas = []
    for linea in texto.splitlines():
        s = linea.strip()
        if re.match(r"^NSR-10\s*[-–—]\s*Cap[ií]tulo\b", s, re.I):
            continue
        if re.fullmatch(r"[A-K]-\d{1,3}", s):
            continue
        lineas.append(s)
    texto = "\n".join(lineas)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def _partir(texto: str, tokenizer, prefijo: str) -> list[str]:
    from _resplit_titulo_f_f46_por_limite_tokens import _sub_particionar_por_tokens_reales

    # Reservar espacio para el prefijo que hace recuperables las piezas hijas.
    piezas = _sub_particionar_por_tokens_reales(texto, tokenizer)
    def acotar(pieza: str) -> list[str]:
        if len(tokenizer.encode(f"{prefijo}{pieza}", add_special_tokens=True)) <= 128:
            return [pieza]
        espacios = [m.start() for m in re.finditer(r"\s+", pieza)]
        if not espacios:
            raise ValueError("Secuencia indivisible superior al límite real")
        corte = min(espacios, key=lambda p: abs(p - len(pieza) // 2))
        if corte == 0:
            raise ValueError("No hay corte válido para pieza larga")
        return acotar(pieza[:corte].rstrip()) + acotar(pieza[corte:].lstrip())

    salida = [f"{prefijo}{sub}" for pieza in piezas for sub in acotar(pieza)]
    original = re.sub(r"\s+", "", texto)
    reconstruido = re.sub(r"\s+", "", "".join(p[len(prefijo):] for p in salida))
    if original != reconstruido:
        raise ValueError("La partición perdió o duplicó contenido")
    return salida


def construir(lote: str, tokenizer, fuente: Path = RAW) -> tuple[list[dict], list[dict]]:
    candidatos = json.loads(fuente.read_text(encoding="utf-8"))
    filas, aplazados = [], []
    for c in candidatos:
        numeral = c["numeral"]
        if not _en_lote(numeral, lote):
            continue
        if numeral in APLAZADOS_MANUALES:
            aplazados.append({"numeral": numeral, "razon": [APLAZADOS_MANUALES[numeral]]})
            continue
        flags = set(c.get("flags", []))
        estado_esperado = "validado_imagen_privada" if lote in {"HSIMB", "K439CHILD"} else "dry_run_sin_validar"
        if flags & OMITIR_FLAGS or c["estado"] != estado_esperado:
            aplazados.append({"numeral": numeral, "razon": sorted(flags & OMITIR_FLAGS) or [c["estado"]]})
            continue
        texto = _limpiar_paginacion(c["texto_privado"])
        for mal, bien in CORRECCIONES_VISUALES.get(numeral, {}).items():
            if texto.count(mal) != 1:
                raise ValueError(f"Corrección visual no aplicable en {numeral}: {mal}")
            texto = texto.replace(mal, bien)
        if not texto.startswith(numeral):
            raise ValueError(f"Encabezado incorrecto en {numeral}")
        if re.search(r"(?m)^NSR-10\s*[-–—]\s*Cap[ií]tulo\b", texto):
            raise ValueError(f"Encabezado de página residual en {numeral}")
        titulo = texto.splitlines()[0][:120]
        partes = _partir(texto, tokenizer, f"NSR-10 Título {numeral[0]} | {numeral} | ")
        raiz = f"NSR10-{numeral[0]}-{numeral.replace('.', '_')}_436"
        for i, pieza in enumerate(partes, 1):
            filas.append({"id": f"{raiz}_p{i}", "capitulo": CAPITULOS[lote],
                          "seccion": numeral, "titulo": titulo, "texto": pieza})
    ids = [f["id"] for f in filas]
    if len(ids) != len(set(ids)):
        raise ValueError("IDs duplicados")
    if any(len(tokenizer.encode(f["texto"], add_special_tokens=True)) > 128 for f in filas):
        raise ValueError("Truncamiento potencial de embeddings")
    return filas, aplazados


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lote", choices=CAPITULOS, required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    ap.add_argument("--env", type=Path)
    ap.add_argument("--raw", type=Path, default=RAW,
                    help="JSON privado bajo raw/; para HSIMB debe tener estado validado_imagen_privada")
    args = ap.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from sentence_transformers import SentenceTransformer

    modelo = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2", local_files_only=True)
    if "raw" not in args.raw.parts:
        raise ValueError("El texto normativo debe permanecer bajo raw/ (gitignored)")
    filas, aplazados = construir(args.lote, modelo.tokenizer, args.raw)
    numerales = sorted({f["seccion"] for f in filas})
    resumen = {"lote": args.lote, "numerales": len(numerales), "filas": len(filas),
               "aplazados": aplazados, "max_tokens": max((len(modelo.tokenizer.encode(f["texto"], add_special_tokens=True)) for f in filas), default=0)}
    print(json.dumps(resumen, ensure_ascii=False))
    if args.dry_run:
        return
    if not args.env or not args.env.is_file():
        raise ValueError("--env debe apuntar al .env local autorizado")
    from dotenv import load_dotenv
    from supabase import create_client

    load_dotenv(args.env)
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    presentes = sb.table("nsr10_chunks").select("id,seccion").in_("seccion", numerales).execute().data
    if presentes:
        raise RuntimeError("La base ya contiene alguno de los numerales: " + ", ".join(sorted({r["seccion"] for r in presentes})))
    vectores = modelo.encode([f["texto"] for f in filas], normalize_embeddings=True, show_progress_bar=False)
    for i in range(0, len(filas), 20):
        batch = [{**f, "embedding": v.tolist()} for f, v in zip(filas[i:i + 20], vectores[i:i + 20])]
        sb.table("nsr10_chunks").upsert(batch, on_conflict="id").execute()
    # Verificación de persistencia por seccion exacta.
    verificados = sb.table("nsr10_chunks").select("id,seccion").in_("id", [f["id"] for f in filas]).execute().data
    if {f["id"] for f in filas} != {v["id"] for v in verificados}:
        raise RuntimeError("Upsert incompleto: IDs faltantes tras consulta")
    # Retrieval real. La RPC puede no poner todos los numerales en top 20;
    # no se oculta el resultado negativo.
    recuperados = []
    for numeral in numerales:
        query = f"NSR-10 {numeral}"
        vec = modelo.encode(query, normalize_embeddings=True).tolist()
        r = sb.rpc("search_knowledge", {"query_embedding": vec, "query_text": query,
                                         "p_norma": None, "match_count": 20, "p_motor": None}).execute().data
        ok = any(row.get("seccion") == numeral and row.get("chunk_id", "").endswith("_436_p1") for row in r)
        recuperados.append({"numeral": numeral, "top20": ok})
    print(json.dumps({"persistidos": len(verificados), "recuperacion": recuperados}, ensure_ascii=False))


if __name__ == "__main__":
    main()
