# Configuración común de infra/aws. Todo se puede sobrescribir con variables de entorno.
# La API corre en AWS Lambda desde el 2026-12-09 (#651); antes, Cloud Run (infra/gcp, retirado).
export REGION="${REGION:-us-east-2}"
export FUNCION="${FUNCION:-structai-api}"
export REPO_ECR="${REPO_ECR:-structai-api}"
export URL_API="${URL_API:-https://ilofixetp2wmovcv7lo45v7ww40hqpvy.lambda-url.us-east-2.on.aws}"
# CLI de AWS: en Windows (Git Bash) suele no estar en el PATH.
if [ -z "${AWS:-}" ]; then
  if command -v aws >/dev/null 2>&1; then AWS=aws; else AWS="/c/Program Files/Amazon/AWSCLIV2/aws.exe"; fi
fi
export AWS
# Git Bash convierte rutas que empiezan por / (p. ej. /aws/lambda/...) al llamar programas de Windows.
export MSYS_NO_PATHCONV=1
