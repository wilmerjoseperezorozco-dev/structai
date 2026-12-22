"""
Carga los 2 manuales oficiales de diseño de pavimentos INVIAS/ICPC (concreto
y asfáltico) a motor_chunks (motor='vias'), generando embeddings locales.
Reemplazan/complementan el "AASHTO-93 adaptado" genérico que hoy usa
motor-vias/pavimentos.py con los métodos oficiales colombianos específicos.

Uso: python scripts/ingesta/pavimentos/ingest_pavimentos.py              # simulación: no escribe
     (con --escribir carga en Supabase)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from carga_segura import argumentos, conectar, exigir_fuentes, raiz_repo, reemplazar  # noqa: E402

ROOT = raiz_repo(__file__)
PAV_DIR = ROOT / "packages" / "construdata" / "normativa_raw" / "pavimentos"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "normativa_general"))
from ingest_normativa import _clean, extract_chunks

from dotenv import load_dotenv
load_dotenv(ROOT / "apps" / "api" / ".env")

DOCS = {
    "concreto": "MAN-PAV-CONCRETO",
    "asfaltico": "MAN-PAV-ASFALTICO",
    "bajos_volumenes": "MAN-PAV-BAJOS-VOLUMENES",
}


def main():
    args = argumentos(__doc__.strip().splitlines()[0])
    exigir_fuentes(PAV_DIR / f"{d}.txt" for d in DOCS)
    sb = conectar()

    norma_ids = {}
    for doc_code, codigo in DOCS.items():
        row = sb.table("normas_registro").select("id").eq("codigo", codigo).execute()
        if not row.data:
            raise RuntimeError(f"{codigo} no existe en normas_registro — correr la migración de vigencia primero")
        norma_ids[doc_code] = row.data[0]["id"]

    all_rows = []
    for doc_code, norma_id in norma_ids.items():
        path = PAV_DIR / f"{doc_code}.txt"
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
                "norma_ref": f"Manual de Pavimentos INVIAS — {doc_code}",
                "contenido": c["embedding_ready"],
                "norma_id": norma_id,
                "motor": "vias",
            })

    print(f"\nTotal chunks pavimentos: {len(all_rows)}")

    reemplazar(sb, "motor_chunks", "norma_id", all_rows, args, esperados=norma_ids.values())


if __name__ == "__main__":
    main()
