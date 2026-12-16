#!/usr/bin/env bash
# Crea (o actualiza) lo que el workflow «Desplegar» necesita en AWS para entrar SIN claves (OIDC de GitHub). Una sola vez.
#
#   bash infra/aws/crear_rol_oidc.sh            # crea o actualiza
#   bash infra/aws/crear_rol_oidc.sh --quitar   # borra el rol (el proveedor OIDC queda)
#
# Qué crea:
#   1. El proveedor OIDC token.actions.githubusercontent.com (si no existe).
#   2. El rol structai-github-despliegue. Solo lo puede asumir un job de ESTE repositorio que corra en el environment
#      «produccion» de GitHub (condición `sub`), y ese environment exige la aprobación del responsable.
#   3. Permisos mínimos, solo sobre lo de StructAI: subir imágenes al repositorio ECR structai-api y actualizar el código
#      de la función structai-api. NO puede cambiar variables de entorno, permisos, la URL ni nada más de la cuenta.
# Se corre con una sesión de administrador (`aws login`). No imprime secretos: un rol OIDC no tiene claves.
set -euo pipefail
cd "$(dirname "$0")/../.."
source infra/aws/config.sh

REPO_GH="${REPO_GH:-wilmerjoseperezorozco-dev/structai}"
ENTORNO_GH="${ENTORNO_GH:-produccion}"
ROL="${ROL:-structai-github-despliegue}"
PROVEEDOR_HOST="token.actions.githubusercontent.com"

CUENTA="$("$AWS" sts get-caller-identity --query Account --output text)" || { echo "Sin sesión de AWS: ejecute 'aws login'."; exit 1; }
PROVEEDOR_ARN="arn:aws:iam::$CUENTA:oidc-provider/$PROVEEDOR_HOST"

if [ "${1:-}" = "--quitar" ]; then
  "$AWS" iam delete-role-policy --role-name "$ROL" --policy-name despliegue-minimo 2>/dev/null || true
  "$AWS" iam delete-role --role-name "$ROL" && echo "Rol $ROL borrado."
  exit 0
fi

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
command -v cygpath >/dev/null 2>&1 && TMPW="$(cygpath -m "$TMP")" || TMPW="$TMP"

echo "[1/3] Proveedor OIDC de GitHub"
if "$AWS" iam get-open-id-connect-provider --open-id-connect-provider-arn "$PROVEEDOR_ARN" >/dev/null 2>&1; then
  echo "  ya existe"
else
  # AWS ya no usa la huella para este proveedor (confía en su almacén de CA), pero la CLI la acepta.
  "$AWS" iam create-open-id-connect-provider --url "https://$PROVEEDOR_HOST" --client-id-list sts.amazonaws.com \
    --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 --query OpenIDConnectProviderArn --output text
fi

echo "[2/3] Rol $ROL (solo $REPO_GH en el environment «$ENTORNO_GH»)"
cat > "$TMP/confianza.json" <<JSON
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Federated": "$PROVEEDOR_ARN"},
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "$PROVEEDOR_HOST:aud": "sts.amazonaws.com",
        "$PROVEEDOR_HOST:sub": "repo:$REPO_GH:environment:$ENTORNO_GH"
      }
    }
  }]
}
JSON
if "$AWS" iam get-role --role-name "$ROL" >/dev/null 2>&1; then
  "$AWS" iam update-assume-role-policy --role-name "$ROL" --policy-document "file://$TMPW/confianza.json"
  echo "  confianza actualizada"
else
  "$AWS" iam create-role --role-name "$ROL" --assume-role-policy-document "file://$TMPW/confianza.json" \
    --max-session-duration 3600 --description "Despliegue de StructAI desde GitHub Actions (OIDC, environment $ENTORNO_GH)" \
    --query Role.Arn --output text
fi

echo "[3/3] Permisos mínimos"
cat > "$TMP/permisos.json" <<JSON
{
  "Version": "2012-10-17",
  "Statement": [
    {"Sid": "LoginECR", "Effect": "Allow", "Action": "ecr:GetAuthorizationToken", "Resource": "*"},
    {"Sid": "ImagenStructAI", "Effect": "Allow",
     "Action": ["ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
                "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer",
                "ecr:DescribeImages"],
     "Resource": "arn:aws:ecr:$REGION:$CUENTA:repository/$REPO_ECR"},
    {"Sid": "CodigoDeLaFuncion", "Effect": "Allow",
     "Action": ["lambda:GetFunction", "lambda:GetFunctionConfiguration", "lambda:UpdateFunctionCode"],
     "Resource": "arn:aws:lambda:$REGION:$CUENTA:function:$FUNCION"}
  ]
}
JSON
"$AWS" iam put-role-policy --role-name "$ROL" --policy-name despliegue-minimo --policy-document "file://$TMPW/permisos.json"
echo "OK. ARN del rol (va en la variable AWS_ROL_DESPLIEGUE del repositorio):"
echo "  arn:aws:iam::$CUENTA:role/$ROL"
