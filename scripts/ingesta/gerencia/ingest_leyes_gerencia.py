"""
Carga las 3 leyes colombianas de contratación pública (Ley 80/1993, Ley
1150/2007, Ley 1474/2011) a motor_chunks (motor='gerencia'), generando
embeddings locales. Le da a motor-gerencia base legal colombiana real,
más allá del PMBOK/EVM genérico que ya tenía.

Uso: python scripts/ingesta/gerencia/ingest_leyes_gerencia.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
LEYES_DIR = ROOT / "packages" / "construdata" / "normativa_raw" / "gerencia_leyes"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "normativa_general"))
from ingest_normativa import _clean, extract_chunks

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

LEYES = {
    "ley80_1993": ("LEY-80-1993", "Ley 80 de 1993"),
    "ley1150_2007": ("LEY-1150-2007", "Ley 1150 de 2007"),
    "ley1474_2011": ("LEY-1474-2011", "Ley 1474 de 2011"),
}


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    exigir_fuentes(LEYES_DIR / f"{d}.txt" for d in LEYES)
    sb = conectar()

    norma_ids = {}
    for doc_code, (codigo, _) in LEYES.items():
        row = sb.table("normas_registro").select("id").eq("codigo", codigo).execute()
        if not row.data:
            raise RuntimeError(f"{codigo} no existe en normas_registro — correr la migración de vigencia primero")
        norma_ids[doc_code] = row.data[0]["id"]

    all_rows = []
    for doc_code, (codigo, norma_label) in LEYES.items():
        path = LEYES_DIR / f"{doc_code}.txt"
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
                "motor": "gerencia",
            })

    print(f"\nTotal chunks leyes de gerencia: {len(all_rows)}")

    reemplazar(sb, "motor_chunks", "norma_id", all_rows, args, esperados=norma_ids.values())


if __name__ == "__main__":
    main()
