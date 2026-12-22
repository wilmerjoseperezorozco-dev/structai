"""
Carga los resúmenes de NTC desde packages/construdata/normativa_raw/ntc/ a Supabase (ntc_chunks), con embeddings locales,
y ofrece el extractor por regex (`extract_chunks`) que usan los demás cargadores.

La parte de NSR-10 se retiró (#1380): cargaba resúmenes con `upsert`, y el corpus vigente es el texto oficial que cargan los
scripts de `scripts/ingesta/nsr10/`. Volver a correrla habría mezclado los resúmenes con el texto oficial.

Los archivos fuente no son JSON válido de forma confiable: pasaron por un
formateador que escapó con backslash caracteres markdown (_ [ ] * ~ ` & ...),
y el campo `contenido_latex` de cada chunk tiene LaTeX con su propio escapado
anidado (LaTeX → JSON → markdown) que rompe cualquier parser JSON estricto o
relajado. Como el único campo que de verdad usamos es `embedding_ready`
(prosa limpia, ya pensada para este uso, sin LaTeX), extraemos los chunks
por regex directamente en vez de exigir que el documento entero sea JSON
válido — es inmune al desorden de contenido_latex.

Uso: python scripts/ingesta/normativa_general/ingest_normativa.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
RAW_DIR = ROOT / "packages" / "construdata" / "normativa_raw"

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

# JSON solo reconoce \" \\ \/ \b \f \n \r \t \uXXXX como escapes válidos. Cualquier
# `\X` con X fuera de ese set es un escape de markdown mal puesto (el formateador
# fuente escapó _ [ ] * ~ ` & # + - . ! ( ) para que no se leyeran como markdown).
_INVALID_ESCAPE = re.compile(r'\\(?!["\\/bfnrtu])')


def _clean(text: str) -> str:
    return _INVALID_ESCAPE.sub("", text)


def _field(name: str) -> re.Pattern:
    return re.compile(rf'"{name}"\s*:\s*"((?:[^"\\]|\\.)*)"')


_CHUNK_ID = _field("chunk_id")
_SECCION = _field("seccion_origen")
_TITULO = _field("titulo")
_EMBEDDING_READY = _field("embedding_ready")
_TITULO_COMPLETO = _field("titulo_completo")
_NORMA = _field("norma")


def _unescape_value(v: str) -> str:
    return v.replace('\\"', '"').replace("\\\\", "\\")


def extract_chunks(cleaned: str) -> list[dict]:
    """Extrae registros chunk_id/seccion_origen/titulo/embedding_ready por regex,
    tolerando que el resto del documento no sea JSON válido."""
    id_matches = list(_CHUNK_ID.finditer(cleaned))
    chunks = []
    for i, m in enumerate(id_matches):
        start = m.start()
        end = id_matches[i + 1].start() if i + 1 < len(id_matches) else len(cleaned)
        block = cleaned[start:end]
        embed_m = _EMBEDDING_READY.search(block)
        if not embed_m:
            continue
        seccion_m = _SECCION.search(block)
        titulo_m = _TITULO.search(block)
        chunks.append({
            "chunk_id": _unescape_value(m.group(1)),
            "seccion_origen": _unescape_value(seccion_m.group(1)) if seccion_m else "",
            "titulo": _unescape_value(titulo_m.group(1)) if titulo_m else "",
            "embedding_ready": _unescape_value(embed_m.group(1)),
        })
    return chunks


# Los .txt de NTC son un array plano de objetos {id, capitulo, norma, titulo,
# contenido, ...} — formato distinto y más simple que el de NSR-10 (sin LaTeX).
_NTC_ID = _field("id")
_NTC_CAPITULO = re.compile(r'"capitulo"\s*:\s*"?(\d+)"?')
_NTC_CONTENIDO = _field("contenido")


def parse_ntc_file(path: Path) -> list[dict]:
    cleaned = _clean(path.read_text(encoding="utf-8"))
    id_matches = list(_NTC_ID.finditer(cleaned))

    rows = []
    for i, m in enumerate(id_matches):
        start = m.start()
        end = id_matches[i + 1].start() if i + 1 < len(id_matches) else len(cleaned)
        block = cleaned[start:end]
        contenido_m = _NTC_CONTENIDO.search(block)
        if not contenido_m:
            continue
        norma_m = _NORMA.search(block)
        titulo_m = _TITULO.search(block)
        norma = _unescape_value(norma_m.group(1)) if norma_m else path.stem.replace("ntc_", "NTC ")
        rows.append({
            "norma": norma,
            "seccion": _unescape_value(m.group(1)),  # el "id" (ej. NTC121_05) hace de sección
            "titulo": _unescape_value(titulo_m.group(1))[:500] if titulo_m else "",
            "contenido": _unescape_value(contenido_m.group(1)),
        })
    return rows


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    sb = conectar()

    ntc_rows: list[dict] = []
    for path in sorted((RAW_DIR / "ntc").glob("*.txt")):
        rows = parse_ntc_file(path)
        print(f"  {path.name}: {len(rows)} chunks")
        ntc_rows.extend(rows)
    reemplazar(sb, "ntc_chunks", "norma", ntc_rows, args, esperados={r["norma"] for r in ntc_rows}, texto=lambda r: r["contenido"])


if __name__ == "__main__":
    main()
