"""
Carga las Resoluciones CRA reales a motor_chunks (motor='aquai'), generando
embeddings locales.

Uso: python scripts/ingesta/cra/ingest_cra_resoluciones.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
CRA_DIR = ROOT / "packages" / "construdata" / "normativa_raw" / "cra"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "normativa_general"))
from ingest_normativa import _clean, extract_chunks

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

RESOLUCIONES = {
    "res_cra_955_2021": ("RES-CRA-955-2021", "Resolución CRA 955 de 2021"),
    "res_cra_956_2021": ("RES-CRA-956-2021", "Resolución CRA 956 de 2021"),
}


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    exigir_fuentes(CRA_DIR / f"{d}.txt" for d in RESOLUCIONES)
    sb = conectar()

    norma_ids = {}
    for doc_code, (codigo, _) in RESOLUCIONES.items():
        row = sb.table("normas_registro").select("id").eq("codigo", codigo).execute()
        if not row.data:
            raise RuntimeError(f"{codigo} no existe en normas_registro — registrarlo primero")
        norma_ids[doc_code] = row.data[0]["id"]

    all_rows = []
    for doc_code, (codigo, norma_label) in RESOLUCIONES.items():
        path = CRA_DIR / f"{doc_code}.txt"
        if not path.exists():
            print(f"  ADVERTENCIA: {path.name} no existe, se omite")
            continue
        cleaned = _clean(path.read_text(encoding="utf-8"))
        chunks = extract_chunks(cleaned)
        print(f"  {doc_code}.txt: {len(chunks)} chunks")
        for c in chunks:
            all_rows.append({
                "seccion": c["seccion_origen"] or c["chunk_id"],
                "titulo": c["titulo"][:500] or c["chunk_id"],
                "norma_ref": norma_label,
                "contenido": c["embedding_ready"],
                "norma_id": norma_ids[doc_code],
                "motor": "aquai",
            })

    print(f"\nTotal chunks Resoluciones CRA: {len(all_rows)}")

    reemplazar(sb, "motor_chunks", "norma_id", all_rows, args, esperados=norma_ids.values())


if __name__ == "__main__":
    main()
