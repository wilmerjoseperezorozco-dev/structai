"""
Carga las 3 normas de ensayo INV-E piloto (631-22, 632-22, 826-22) a
motor_chunks (motor='vias'), generando embeddings locales.

Uso: python scripts/ingesta/normas_ensayo/ingest_normas_ensayo.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
NORMAS_DIR = ROOT / "packages" / "construdata" / "normativa_raw" / "vias"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "normativa_general"))
from ingest_normativa import _clean, extract_chunks

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

NORMAS = {
    "inv_e_631_22": ("INV-E-631-22", "INV E-631-22"),
    "inv_e_632_22": ("INV-E-632-22", "INV E-632-22"),
    "inv_e_826_22": ("INV-E-826-22", "INV E-826-22"),
}


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    exigir_fuentes(NORMAS_DIR / f"{d}.txt" for d in NORMAS)
    sb = conectar()

    norma_ids = {}
    for doc_code, (codigo, _) in NORMAS.items():
        row = sb.table("normas_registro").select("id").eq("codigo", codigo).execute()
        if not row.data:
            raise RuntimeError(f"{codigo} no existe en normas_registro — registrarlo primero")
        norma_ids[doc_code] = row.data[0]["id"]

    all_rows = []
    for doc_code, (codigo, norma_label) in NORMAS.items():
        path = NORMAS_DIR / f"{doc_code}.txt"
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
                "motor": "vias",
            })

    print(f"\nTotal chunks normas de ensayo: {len(all_rows)}")

    reemplazar(sb, "motor_chunks", "norma_id", all_rows, args, esperados=norma_ids.values())


if __name__ == "__main__":
    main()
