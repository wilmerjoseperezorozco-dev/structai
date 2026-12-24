#!/usr/bin/env bash
# Crea el environment «produccion» de GitHub para el workflow «Desplegar» y guarda el ARN del rol. Una sola vez.
#
#   bash infra/aws/preparar_entorno_github.sh arn:aws:iam::<cuenta>:role/structai-github-despliegue
#
# - Revisor obligatorio: el dueño del repositorio. Ningún despliegue corre sin que apruebe en GitHub.
# - Solo la rama master puede desplegar (política de ramas del environment).
# - El ARN del rol va como VARIABLE (no es secreto: sin el token OIDC de este repositorio no sirve de nada).
# Requiere `gh` con permisos de administración del repositorio.
set -euo pipefail
ROL_ARN="${1:?Falta el ARN del rol (lo imprime infra/aws/crear_rol_oidc.sh)}"
REPO_GH="${REPO_GH:-wilmerjoseperezorozco-dev/structai}"
DUENO="${REPO_GH%%/*}"
ID="$(gh api "users/$DUENO" -q .id)"

gh api -X PUT "repos/$REPO_GH/environments/produccion" --input - >/dev/null <<JSON
{"wait_timer": 0, "prevent_self_review": false,
 "reviewers": [{"type": "User", "id": $ID}],
 "deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
JSON
gh api -X POST "repos/$REPO_GH/environments/produccion/deployment-branch-policies" -f name=master -f type=branch >/dev/null 2>&1 \
  || echo "  (la política de rama master ya existía)"
gh variable set AWS_ROL_DESPLIEGUE --repo "$REPO_GH" --body "$ROL_ARN"
echo "OK: environment produccion (revisor $DUENO, solo master) y variable AWS_ROL_DESPLIEGUE."
