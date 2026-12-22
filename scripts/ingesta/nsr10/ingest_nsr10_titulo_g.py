"""
Carga el Título G real de NSR-10 (Estructuras de Madera y Estructuras de
Guadua) a nsr10_chunks, generando embeddings locales (mismo modelo que el
resto del proyecto: paraphrase-multilingual-MiniLM-L12-v2, 384-dim).

Gap real cerrado: Título G nunca había sido cargado. Vinculado a
normas_registro (NSR10-TITULO-G) via norma_id — a diferencia de los demás
Títulos A-J ya existentes, que siguen con norma_id NULL (esa reauditoría
queda para otra sesión, ver notas_vigencia de NSR10-TITULO-G).

Uso: python scripts/ingesta/nsr10/ingest_nsr10_titulo_g.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
CHUNKS_PATH = ROOT / "packages" / "construdata" / "normativa_raw" / "nsr10" / "titulo_g_chunks.jsonl"

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

CODIGO = "NSR10-TITULO-G"


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    exigir_fuentes([CHUNKS_PATH])
    sb = conectar()

    row = sb.table("normas_registro").select("id").eq("codigo", CODIGO).execute()
    if not row.data:
        raise RuntimeError(f"{CODIGO} no existe en normas_registro — registrarlo primero")
    norma_id = row.data[0]["id"]

    chunks = [json.loads(line) for line in CHUNKS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"Total chunks Título G: {len(chunks)}")

    all_rows = []
    for c in chunks:
        all_rows.append({
            "id": c["id"],
            "capitulo": c["capitulo"],
            "seccion": c["seccion"],
            "titulo": c["titulo"][:500],
            "texto": c["texto"],
            "norma_id": norma_id,
        })

    reemplazar(sb, "nsr10_chunks", "norma_id", all_rows, args, esperados=[norma_id],
               texto=lambda r: f"{r['titulo']}. {r['texto']}")


if __name__ == "__main__":
    main()
