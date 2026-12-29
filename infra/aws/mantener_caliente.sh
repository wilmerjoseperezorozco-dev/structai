#!/usr/bin/env bash
# Mantiene caliente un contenedor de la API en Lambda (2026-12-11). Uso: bash infra/aws/mantener_caliente.sh [--quitar]
#
# Por qué: un contenedor nuevo tardaba ~100 s en la primera consulta (importar torch y cargar el modelo de embeddings,
# el índice RAG y el enrutador), mientras Groq respondía en 2 s. Una regla de EventBridge invoca la función cada
# 5 minutos; Lambda Web Adapter entrega ese evento (no HTTP) a POST /events, que carga todo y actualiza las noticias
# como mucho cada 3 h (apps/api/main.py: evento_programado). Costo: ~288 invocaciones cortas al día.
# Limitación: calienta UN contenedor. Si llegan dos consultas a la vez, la segunda puede caer en uno frío.
# Idempotente: se puede correr de nuevo sin duplicar nada. --quitar borra la regla y el permiso.
set -euo pipefail
cd "$(dirname "$0")/../.."
source infra/aws/config.sh
REGLA="${REGLA_CALIENTE:-structai-api-mantener-caliente}"
SID="eventbridge-${REGLA}"

if [ "${1:-}" = "--quitar" ]; then
  "$AWS" events remove-targets --region "$REGION" --rule "$REGLA" --ids 1 >/dev/null 2>&1 || true
  "$AWS" events delete-rule --region "$REGION" --name "$REGLA" >/dev/null 2>&1 || true
  "$AWS" lambda remove-permission --region "$REGION" --function-name "$FUNCION" --statement-id "$SID" >/dev/null 2>&1 || true
  echo "Regla $REGLA quitada."; exit 0
fi

ARN_FUNCION="$("$AWS" lambda get-function --region "$REGION" --function-name "$FUNCION" --query Configuration.FunctionArn --output text)"
ARN_REGLA="$("$AWS" events put-rule --region "$REGION" --name "$REGLA" --schedule-expression "rate(5 minutes)" \
  --state ENABLED --description "Mantiene caliente $FUNCION (POST /events)" --query RuleArn --output text)"
"$AWS" lambda add-permission --region "$REGION" --function-name "$FUNCION" --statement-id "$SID" \
  --action lambda:InvokeFunction --principal events.amazonaws.com --source-arn "$ARN_REGLA" >/dev/null 2>&1 \
  || echo "  (el permiso ya existía)"
"$AWS" events put-targets --region "$REGION" --rule "$REGLA" --targets "Id=1,Arn=$ARN_FUNCION" --query FailedEntryCount --output text
echo "Regla $REGLA: rate(5 minutes) -> $FUNCION"
