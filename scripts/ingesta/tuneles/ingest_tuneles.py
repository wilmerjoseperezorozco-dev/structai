"""
Carga el Manual de Túneles de Carretera para Colombia (Edición 2021) a
motor_chunks (motor='vias'), generando embeddings locales. Módulo nuevo
para motor-vias -- Túneles nunca se había portado (el "documento masivo"
original solo cubría diseño geométrico/pavimentos/mantenimiento/topografía/
NTC materiales).

Uso: python scripts/ingesta/tuneles/ingest_tuneles.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
RAW_PATH = ROOT / "packages" / "construdata" / "normativa_raw" / "tuneles" / "tuneles.txt"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "normativa_general"))
from ingest_normativa import _clean, extract_chunks

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    exigir_fuentes([RAW_PATH])
    sb = conectar()

    norma_row = sb.table("normas_registro").select("id").eq("codigo", "MAN-TUNELES-2021").execute()
    if not norma_row.data:
        raise RuntimeError("MAN-TUNELES-2021 no existe en normas_registro — correr la migración de vigencia primero")
    norma_id = norma_row.data[0]["id"]

    cleaned = _clean(RAW_PATH.read_text(encoding="utf-8"))
    chunks = extract_chunks(cleaned)
    print(f"Chunks parseados de tuneles.txt: {len(chunks)}")

    rows = [{
        "seccion": c["seccion_origen"] or c["chunk_id"],
        "titulo": c["titulo"][:500] or c["chunk_id"],
        "norma_ref": "Manual de Túneles de Carretera para Colombia (Edición 2021, INVIAS)",
        "contenido": c["embedding_ready"],
        "norma_id": norma_id,
        "motor": "vias",
    } for c in chunks]

    reemplazar(sb, "motor_chunks", "norma_id", rows, args, esperados=[norma_id])


if __name__ == "__main__":
    main()
