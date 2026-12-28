#!/usr/bin/env bash
# Contexto de construcción aislado para la imagen de Lambda (#844). Uso: bash infra/aws/contexto_build.sh <carpeta_vacía>
#
# Antes, `docker build .` usaba el checkout como contexto y `.dockerignore` como lista negra: cualquier archivo local
# no versionado que no coincidiera con un patrón entraba en la imagen, y la etiqueta $SHA no lo identificaba.
# Ahora el contexto es una lista blanca:
#   1. los archivos versionados del commit HEAD exacto (`git archive`), y
#   2. el índice RAG local autorizado (gitignored), solo si su sha256 coincide con su manifiesto.
# Nada más del disco local entra. Imprime el sha256 del índice para el registro del despliegue.
set -euo pipefail
DEST="${1:?Falta la carpeta de destino}"
cd "$(dirname "$0")/../.."
INDICE_DIR="${INDICE_DIR:-apps/api/datos_indice}"   # se puede cambiar solo para las pruebas
PY="${PY:-python}"

[ -d "$DEST" ] && [ -z "$(ls -A "$DEST")" ] || { echo "El destino debe ser una carpeta vacía: $DEST" >&2; exit 1; }

git archive --format=tar HEAD | tar -x -C "$DEST"

INDICE="$INDICE_DIR/indice_rag.npz"
MANI="$INDICE_DIR/indice_rag.manifiesto.json"
if [ "${SIN_INDICE_RAG:-}" = "1" ]; then
  echo "  contexto: solo el commit (SIN_INDICE_RAG=1: índice RAG omitido; el archivo local no se modifica)"
elif [ -f "$INDICE" ]; then
  [ -f "$MANI" ] || { echo "Hay índice RAG sin manifiesto: no se arma el contexto." >&2; exit 1; }
  mkdir -p "$DEST/apps/api/datos_indice"
  cp "$INDICE" "$MANI" "$DEST/apps/api/datos_indice/"
  # Verifica la COPIA que va al contexto, no el original (evita que cambie entre la verificación y la copia).
  # En Git Bash para Windows, Python necesita la ruta en forma C:/... (mktemp da /tmp/..., que Python no resuelve).
  COPIA="$DEST/apps/api/datos_indice/indice_rag.npz"
  command -v cygpath >/dev/null 2>&1 && COPIA="$(cygpath -m "$COPIA")"
  "$PY" - "$COPIA" <<'PY' || { echo "El índice copiado no coincide con su manifiesto." >&2; exit 1; }
import hashlib, json, sys
from pathlib import Path
r = Path(sys.argv[1])
m = json.loads(r.with_suffix(".manifiesto.json").read_text(encoding="utf-8"))
h = hashlib.sha256(r.read_bytes()).hexdigest()
assert h == m["sha256"], "sha256"
print(f"  contexto: commit + índice RAG sha256 {h}")
PY
else
  echo "  contexto: solo el commit (sin índice RAG local)"
fi
