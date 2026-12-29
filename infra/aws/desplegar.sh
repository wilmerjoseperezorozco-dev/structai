#!/usr/bin/env bash
# Construye, verifica y despliega la API en AWS Lambda (#664). Uso: bash infra/aws/desplegar.sh [--sin-pruebas]
#
# - Se corre desde una carpeta limpia en origin/master (un worktree nuevo). Con cambios sin confirmar no despliega.
# - Antes de construir, actualiza la instantánea del índice RAG local (apps/api/datos_indice/, gitignored pero SÍ va en
#   la imagen: .dockerignore no la excluye) con UNA lectura de solo lectura de Supabase, solo si las tablas cambiaron.
#   Sin ella la API funciona, pero cada consulta va a las RPC de Supabase. Así quedó la primera imagen de Lambda.
# - La imagen se construye desde un contexto aislado (infra/aws/contexto_build.sh, #844): los archivos versionados del
#   commit y el índice RAG verificado por sha256. Ningún otro archivo local (no versionado o ignorado) entra.
#   La clave se lee de ENV_API (por defecto apps/api/.env del clon principal) y nunca se imprime.
# - Prueba la imagen candidata EN LOCAL (sistema de archivos de solo lectura y usuario sin privilegios, como Lambda)
#   antes de subirla: la Function URL apunta a $LATEST y no hay revisión sin tráfico como en Cloud Run.
# - Después de actualizar la función, repite la verificación contra producción. Si falla, revierte sola a la imagen
#   anterior (ECR conserva 2 imágenes por la regla de ciclo de vida).
# Requisitos: Docker Desktop encendido, AWS CLI con sesión (`aws login`) y PY = un Python con httpx, python-dotenv,
# numpy y pytest (por defecto `python`).
set -euo pipefail
cd "$(dirname "$0")/../.."
source infra/aws/config.sh

SIN_PRUEBAS=0; [ "${1:-}" = "--sin-pruebas" ] && SIN_PRUEBAS=1
ENV_API="${ENV_API:-$HOME/dev/structai/apps/api/.env}"
# En Git Bash para Windows, Python necesita la ruta en forma C:/...
command -v cygpath >/dev/null 2>&1 && ENV_API="$(cygpath -m "$ENV_API")"
SHA="$(git rev-parse --short HEAD)"
PY="${PY:-python}"   # Python con httpx, python-dotenv, numpy y pytest (p. ej. el entorno de apps/api)

echo "[1/7] Requisitos y árbol limpio ($SHA)"
docker info >/dev/null 2>&1 || { echo "Docker no responde: encienda Docker Desktop."; exit 1; }
"$AWS" --version >/dev/null 2>&1 || { echo "No se encontró la CLI de AWS (variable AWS)."; exit 1; }
CUENTA="$("$AWS" sts get-caller-identity --query Account --output text 2>/dev/null)" || { echo "Sin sesión de AWS: ejecute 'aws login'."; exit 1; }
git diff --quiet && git diff --cached --quiet || { echo "Hay cambios sin confirmar: se despliega solo un commit."; exit 1; }
git fetch -q origin master
if [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/master)" ] && [ "${PERMITIR_RAMA:-}" != "1" ]; then
  echo "HEAD no es origin/master. Para desplegar otra cosa: PERMITIR_RAMA=1 (y decirlo en el issue)."; exit 1
fi
ECR="$CUENTA.dkr.ecr.$REGION.amazonaws.com/$REPO_ECR"

echo "[2/7] Pruebas mínimas"
if [ "$SIN_PRUEBAS" -eq 0 ]; then
  (cd apps/api && SUPABASE_URL=http://localhost:54321 SUPABASE_JWT_SECRET=local "$PY" -m pytest -q \
     tests/test_indice_local.py ../../infra/aws/test_llamadas_reales.py ../../infra/aws/test_contexto_build.py) \
     || { echo "Pruebas fallidas: no se despliega."; exit 1; }
fi

echo "[3/7] Índice RAG local"
INDICE="apps/api/datos_indice/indice_rag.npz"
if [ "${SIN_INDICE_RAG:-}" = "1" ]; then
  echo "  SIN_INDICE_RAG=1: imagen sin índice local (la API usará las RPC de Supabase)."
  # #1345: el índice del checkout no se toca; contexto_build.sh lo omite del contexto (hereda la variable).
  export SIN_INDICE_RAG
else
  [ -f "$ENV_API" ] || { echo "No existe ENV_API=$ENV_API (hace falta para leer Supabase)."; exit 1; }
  # Máquina nueva: se parte del índice que ya corre en producción y solo se lee Supabase si la huella de la base cambió.
  [ -f "$INDICE" ] || "$PY" infra/aws/indice_desde_ecr.py "$(dirname "$INDICE")" \
    || echo "  sin índice previo: se descargan las tablas de Supabase"
  "$PY" scripts/rag/construir_indice_local.py --si-cambio --env "$ENV_API" \
    || { echo "No se pudo construir el índice RAG local (SIN_INDICE_RAG=1 para omitirlo)."; exit 1; }
  "$PY" - "$INDICE" <<'PY' || { echo "El índice no pasó la verificación sha256: no se despliega."; exit 1; }
import hashlib, json, sys
from pathlib import Path
r = Path(sys.argv[1]); m = json.loads(r.with_suffix(".manifiesto.json").read_text(encoding="utf-8"))
assert hashlib.sha256(r.read_bytes()).hexdigest() == m["sha256"], "sha256"
print(f"  {r.name}: {m['bytes'] / 1e6:.1f} MB, {sum(m['filas_por_corpus'].values()):,} filas, construido {m['construido_en']}, "
      f"sha256 {m['sha256'][:12]}, datos {m.get('hash_datos', 'sin hash (manifiesto viejo)')[:12]}")
PY
fi

echo "[4/7] Construcción de la imagen $REPO_ECR:$SHA"
# Contexto aislado (#844): solo los archivos versionados de $SHA más el índice RAG verificado; nada más del disco local.
CTX="$(mktemp -d)"
command -v cygpath >/dev/null 2>&1 && CTX_DOCKER="$(cygpath -m "$CTX")" || CTX_DOCKER="$CTX"
PY="$PY" bash infra/aws/contexto_build.sh "$CTX" || { rm -rf "$CTX"; exit 1; }
# Lambda no acepta índices OCI: sin atestaciones (provenance/SBOM) buildx sube un manifiesto simple (2026-12-09).
construir() {
  docker build -q --platform linux/amd64 --provenance=false --sbom=false "$@" \
    -f "$CTX_DOCKER/apps/api/Dockerfile.lambda" -t "$REPO_ECR:$SHA" "$CTX_DOCKER" >/dev/null
}
# public.ecr.aws limita las descargas anónimas por IP y las máquinas de GitHub la comparten (2026-12-23). Solo ante ese
# rechazo se usa el mismo adaptador, comprobado por sha256, sacado de la imagen que ya corre en producción.
LOG_BUILD="$(mktemp)"
if ! construir 2>"$LOG_BUILD"; then
  cat "$LOG_BUILD" >&2
  grep -q 'aws-lambda-adapter' "$LOG_BUILD" && grep -qiE 'toomanyrequests|429 Too Many Requests' "$LOG_BUILD" \
    || { rm -rf "$CTX" "$LOG_BUILD"; exit 1; }
  echo "  el registro público limitó la descarga del adaptador: se toma de la imagen de producción"
  ADAP="$(mktemp -d)"
  command -v cygpath >/dev/null 2>&1 && ADAP="$(cygpath -m "$ADAP")"
  "$PY" infra/aws/adaptador_desde_ecr.py "$ADAP" \
    && construir --build-context "public.ecr.aws/awsguru/aws-lambda-adapter:0.9.1=$ADAP" \
    || { rm -rf "$CTX" "$LOG_BUILD" "$ADAP"; exit 1; }
  rm -rf "$ADAP"
fi
rm -f "$LOG_BUILD"
rm -rf "$CTX"

# Verificación de una URL. Sale 1 si algo falla; imprime solo códigos y el estado del índice, nunca secretos.
verificar() {
  local url="$1" fallo=0 code
  for ruta in /health /proyecto/salud /orquestador/salud /analisis/salud /concreto/salud /geotecnia/salud /pilotes/salud /licuacion/salud /redes/salud /data-status; do
    code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 120 "$url$ruta" || true)"
    echo "  $ruta -> ${code:-000}"; [ "${code:-000}" = "200" ] || fallo=1
  done
  if [ "${SIN_INDICE_RAG:-}" != "1" ]; then
    curl -s --max-time 120 "$url/health?deep=true" | "$PY" -c "import sys,json; e=json.load(sys.stdin)['dependencias']['indice_rag_local']; print('  indice_rag_local ->', {k: e.get(k) for k in ('activo', 'error', 'filas', 'construido_en')}); assert e.get('activo'), e" || fallo=1
  fi
  return $fallo
}

echo "[5/7] Imagen candidata en local (solo lectura, sin privilegios, como Lambda)"
PUERTO="${PUERTO_PRUEBA:-8099}"
# Credenciales FALSAS para levantar la imagen sin tocar Supabase: el JWT es {"alg":"HS256"}.{}."falsa", no una clave.
CLAVE_FALSA="eyJhbGciOiJIUzI1NiJ9.e30.ZmFsc2E"  # gitleaks:allow (valor de prueba, ver la línea anterior)
CID="$(docker run -d --rm --read-only --tmpfs /tmp:size=512m --user 1000:1000 -p "$PUERTO:8000" \
  -e SUPABASE_URL=https://ejemplo.supabase.co -e "SUPABASE_SERVICE_KEY=$CLAVE_FALSA" \
  -e GROQ_API_KEY=falsa -e SUPABASE_JWT_SECRET=x "$REPO_ECR:$SHA")"
trap 'docker stop "$CID" >/dev/null 2>&1 || true' EXIT
for _ in $(seq 1 60); do curl -s -o /dev/null --max-time 2 "http://localhost:$PUERTO/health" && break; sleep 2; done
# /data-status consulta Supabase: con credenciales falsas en local no se exige.
LOCAL_OK=1
for ruta in /health /proyecto/salud /orquestador/salud /analisis/salud /concreto/salud /pilotes/salud /licuacion/salud; do
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 60 "http://localhost:$PUERTO$ruta" || true)"
  echo "  $ruta -> ${code:-000}"; [ "${code:-000}" = "200" ] || LOCAL_OK=0
done
if [ "${SIN_INDICE_RAG:-}" != "1" ]; then
  curl -s --max-time 120 "http://localhost:$PUERTO/health?deep=true" | "$PY" -c "import sys,json; e=json.load(sys.stdin)['dependencias']['indice_rag_local']; print('  indice_rag_local ->', e.get('activo')); assert e.get('activo')" || LOCAL_OK=0
fi
docker stop "$CID" >/dev/null 2>&1 || true; trap - EXIT
[ "$LOCAL_OK" = 1 ] || { echo "X La imagen candidata falló en local: no se sube."; exit 1; }

echo "[6/7] Subida a ECR y actualización de la función"
"$AWS" ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "${ECR%/*}" >/dev/null
docker tag "$REPO_ECR:$SHA" "$ECR:$SHA"
docker push -q "$ECR:$SHA" >/dev/null
DIGEST="$("$AWS" ecr describe-images --region "$REGION" --repository-name "$REPO_ECR" --image-ids imageTag="$SHA" --query 'imageDetails[0].imageDigest' --output text)"
TIPO="$("$AWS" ecr describe-images --region "$REGION" --repository-name "$REPO_ECR" --image-ids imageTag="$SHA" --query 'imageDetails[0].imageManifestMediaType' --output text)"
case "$TIPO" in
  *image.index*|*manifest.list*) echo "X ECR recibió un índice ($TIPO); Lambda no lo acepta. No se actualiza."; exit 1;;
esac
ANTERIOR="$("$AWS" lambda get-function --region "$REGION" --function-name "$FUNCION" --query Code.ImageUri --output text)"
echo "  imagen anterior: $ANTERIOR"; echo "  imagen nueva:    $ECR@$DIGEST ($SHA)"
"$AWS" lambda update-function-code --region "$REGION" --function-name "$FUNCION" --image-uri "$ECR@$DIGEST" --query LastUpdateStatus --output text
"$AWS" lambda wait function-updated-v2 --region "$REGION" --function-name "$FUNCION"

echo "[7/7] Verificación en producción ($URL_API)"
if ! verificar "$URL_API"; then
  echo "X Producción no pasó la verificación: se revierte a $ANTERIOR"
  "$AWS" lambda update-function-code --region "$REGION" --function-name "$FUNCION" --image-uri "$ANTERIOR" --query LastUpdateStatus --output text
  "$AWS" lambda wait function-updated-v2 --region "$REGION" --function-name "$FUNCION"
  echo "  Logs: $AWS logs tail /aws/lambda/$FUNCION --region $REGION --since 15m"
  exit 1
fi
# Condición 4 de docs/REGLAS_MOTORES_DE_CALCULO.md (llamadas reales contra un cálculo a mano). Sin TOKEN_PRUEBA (JWT de
# Supabase) el script lo dice y no afirma la condición.
# #1060: un cálculo que no coincide deja el despliegue en rojo. No se revierte solo: lo decide una persona con el comando de abajo.
REAL=0; PYTHONIOENCODING=utf-8 "$PY" infra/aws/llamadas_reales.py "$URL_API" || REAL=$?
case "$REAL" in
  0) echo "OK Desplegado $SHA ($DIGEST); llamadas reales correctas.";;
  3) echo "OK Desplegado $SHA ($DIGEST), SIN VERIFICAR los cálculos en producción (condición 4).";;
  *) echo "X $SHA ($DIGEST) quedó en producción, pero una llamada real falló o no coincide con el cálculo a mano.";;
esac
echo "Para revertir: \"$AWS\" lambda update-function-code --region $REGION --function-name $FUNCION --image-uri $ANTERIOR"
case "$REAL" in 0|3) ;; *) exit 1;; esac
