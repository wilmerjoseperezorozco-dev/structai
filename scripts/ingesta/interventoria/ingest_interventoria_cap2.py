"""
Carga el Capítulo 2 (Supervisión de Contratos y Convenios) del Manual de
Interventoría INVIAS a motor_chunks (motor='gerencia'), vinculado a la
norma que lo adopta (RES-970-2024).

Uso: python scripts/ingesta/interventoria/ingest_interventoria_cap2.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
RAW_PATH = ROOT / "packages" / "construdata" / "normativa_raw" / "gerencia_leyes" / "interventoria_cap2_supervision.txt"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "normativa_general"))
from ingest_normativa import _clean, extract_chunks

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

CODIGO = "RES-970-2024"
NORMA_LABEL = "Manual de Interventoría y Supervisión de Obra Pública — Capítulo 2 (Resolución 970/2024)"


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    exigir_fuentes([RAW_PATH])
    sb = conectar()

    row = sb.table("normas_registro").select("id").eq("codigo", CODIGO).execute()
    if not row.data:
        raise RuntimeError(f"{CODIGO} no existe en normas_registro — registrarlo primero")
    norma_id = row.data[0]["id"]

    cleaned = _clean(RAW_PATH.read_text(encoding="utf-8"))
    chunks = extract_chunks(cleaned)
    print(f"Total chunks Capítulo 2 Supervisión: {len(chunks)}")

    all_rows = []
    for c in chunks:
        all_rows.append({
            "seccion": c["seccion_origen"] or c["chunk_id"],
            "titulo": c["titulo"][:500] or c["chunk_id"],
            "norma_ref": NORMA_LABEL,
            "contenido": c["embedding_ready"],
            "norma_id": norma_id,
            "motor": "gerencia",
        })

    reemplazar(sb, "motor_chunks", "norma_id", all_rows, args, esperados=[norma_id])


if __name__ == "__main__":
    main()
