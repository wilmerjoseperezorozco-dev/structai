"""Saca el índice RAG de la imagen que ya corre en producción, para no volver a descargarlo de Supabase.

Paso previo de infra/aws/desplegar.sh en una máquina nueva: sin esto cada despliegue baja las tablas completas aunque no
hayan cambiado. Aquí no se decide si sirve: lo decide construir_indice_local.py --si-cambio con la huella de la base.
Solo escribe si el sha256 coincide con el del manifiesto. Uso: python indice_desde_ecr.py CARPETA
"""

import hashlib
import io
import json
import os
import sys
import tarfile

from adaptador_desde_ecr import bajar_capa, capas

CARPETA = "app/apps/api/datos_indice/"
ARCHIVOS = ("indice_rag.npz", "indice_rag.manifiesto.json")
MAX_CAPA = 400_000_000  # la capa del código pesa menos; las de PyTorch y los modelos, más


def extraer(capa: bytes) -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(capa)) as tar:
        return {
            m.name.rsplit("/", 1)[1]: tar.extractfile(m).read()
            for m in tar
            if m.isfile() and m.name.removeprefix("./") in {CARPETA + a for a in ARCHIVOS}
        }


def main(carpeta: str) -> None:
    hallados: dict[str, bytes] = {}
    for c in capas():
        if c["size"] > MAX_CAPA:
            break
        hallados = extraer(bajar_capa(c["digest"]))
        if set(hallados) == set(ARCHIVOS):
            break
    if set(hallados) != set(ARCHIVOS):
        raise SystemExit("  la imagen de producción no trae índice RAG")
    npz, manifiesto = (hallados[a] for a in ARCHIVOS)
    if hashlib.sha256(npz).hexdigest() != json.loads(manifiesto)["sha256"]:
        raise SystemExit("  el índice de la imagen de producción no coincide con su manifiesto")
    os.makedirs(carpeta, exist_ok=True)
    for a in ARCHIVOS:
        with open(os.path.join(carpeta, a), "wb") as f:
            f.write(hallados[a])
    print(f"  índice de la imagen de producción: {len(npz) / 1e6:.1f} MB")


if __name__ == "__main__":
    main(sys.argv[1])
