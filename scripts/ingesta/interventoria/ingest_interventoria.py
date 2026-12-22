"""
Carga el Manual de Interventoría de Obra Pública 2022 (INVIAS) a
motor_chunks (motor='gerencia'), generando embeddings locales. Complemento
procedimental/técnico de las 3 leyes de contratación pública ya cargadas
(Ley 80/1150/1474) — ver scripts/ingesta/gerencia/ingest_leyes_gerencia.py.

Uso: python scripts/ingesta/interventoria/ingest_interventoria.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
RAW_PATH = ROOT / "packages" / "construdata" / "normativa_raw" / "gerencia_leyes" / "manual_interventoria_2022.txt"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "normativa_general"))
from ingest_normativa import _clean, extract_chunks

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

CODIGO = "MAN-INTERVENTORIA-2022"
NORMA_LABEL = "Manual de Interventoría de Obra Pública 2022 (INVIAS, MEPI-MN1 v1)"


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
    print(f"  manual_interventoria_2022.txt: {len(chunks)} chunks")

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

    print(f"\nTotal chunks Manual de Interventoría: {len(all_rows)}")

    reemplazar(sb, "motor_chunks", "norma_id", all_rows, args, esperados=[norma_id])


if __name__ == "__main__":
    main()
