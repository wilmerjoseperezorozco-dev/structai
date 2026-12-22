"""
Carga el corpus SGSST (Seguridad y Salud en el Trabajo) desde
packages/construdata/normativa_raw/sgsst/ a Supabase (ntc_chunks — mismo
lugar donde ya viven NSR-10/NTC, para que el RAG general los recupere juntos
en una sola consulta), generando embeddings locales.

Reutiliza el extractor por regex de ingest_normativa.py (extract_chunks):
los archivos fuente de esta carpeta traen la misma estructura chunk_id/
seccion_origen/titulo/embedding_ready que los de NSR-10, extraída
directamente de Google Drive (carpeta SGSST) con el formato "RAG+CAG" que
ya se usó para el resto del corpus normativo — no se inventa contenido, se
reutiliza el mismo pipeline de extracción ya probado.

Uso: python scripts/ingesta/normativa_general/ingest_sgsst.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
RAW_DIR = ROOT / "packages" / "construdata" / "normativa_raw" / "sgsst"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "normativa_general"))
from ingest_normativa import _clean, extract_chunks  # reutiliza el extractor ya probado

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

# norma -> archivo fuente (un archivo = una norma completa, igual que NSR-10)
SGSST_FILES = {
    "decreto_1072_2015.txt": "Decreto 1072 de 2015",
    "resolucion_0312_2019.txt": "Resolución 0312 de 2019",
    "ley_1562_2012.txt": "Ley 1562 de 2012",
}


def parse_sgsst_file(path: Path, norma: str) -> list[dict]:
    cleaned = _clean(path.read_text(encoding="utf-8"))
    rows = []
    for chunk in extract_chunks(cleaned):
        rows.append({
            "norma": norma,
            "seccion": chunk["seccion_origen"],
            "titulo": chunk["titulo"][:500],
            "contenido": chunk["embedding_ready"],
        })
    return rows


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    exigir_fuentes(RAW_DIR / f for f in SGSST_FILES)
    sb = conectar()

    all_rows: list[dict] = []
    for filename, norma in SGSST_FILES.items():
        path = RAW_DIR / filename
        rows = parse_sgsst_file(path, norma)
        print(f"  {filename}: {len(rows)} chunks ({norma})")
        all_rows.extend(rows)

    print(f"\nTotal SGSST: {len(all_rows)} chunks")
    # «Decreto 1072 de 2015» también es la etiqueta de los 49 artículos oficiales del Capítulo 6 (ingest_decreto_1072_sgsst.py),
    # vinculados al registro: reemplazar() detiene la carga antes de quitarlos.
    reemplazar(sb, "ntc_chunks", "norma", all_rows, args, esperados=SGSST_FILES.values(), texto=lambda r: r["contenido"])


if __name__ == "__main__":
    main()
