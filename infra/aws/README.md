# infra/aws — API en AWS Lambda

Desde el **2026-12-09** la API (`apps/api`) corre en **AWS Lambda** como imagen de contenedor (#651). Antes corría en Cloud Run, y esos scripts quedan en `infra/gcp/` como historia. Se mudó porque la facturación del proyecto de Google Cloud quedó detenida.

| Recurso | Valor |
|---|---|
| Región | `us-east-2` |
| Función | `structai-api`: imagen de contenedor, x86_64, 2 048 MB, tiempo máximo 120 s |
| URL pública | Function URL sin IAM (`AuthType NONE`); la autenticación la hace la API con el JWT de Supabase. El CORS lo maneja FastAPI, no la URL |
| Imagen | ECR `structai-api`; la regla de ciclo de vida conserva 2 imágenes, la actual y la anterior para revertir |
| Construcción | `apps/api/Dockerfile.lambda`, con el adaptador [Lambda Web Adapter](https://github.com/awslabs/aws-lambda-web-adapter) delante de uvicorn |
| Rol | `structai-api-lambda`, solo con permisos básicos de ejecución (escribir registros) |
| Registros | CloudWatch `/aws/lambda/structai-api`, retención 7 días |
| Presupuesto | AWS Budgets `structai-1usd`, con aviso al 50 %, al 100 % y al pronóstico |

## Desplegar desde GitHub, sin iniciar sesión en AWS (recomendado)

El workflow **Desplegar** (`.github/workflows/desplegar.yml`) corre el mismo `desplegar.sh` en un runner de GitHub:

1. En GitHub: **Actions → Desplegar → Run workflow** (rama `master`).
2. GitHub pide la **aprobación** del responsable (environment `produccion`). Sin ella no empieza.
3. Comprueba que el CI de ese commit terminó en verde.
4. Cambia el token OIDC del job por credenciales de AWS **de una hora**, con el rol `structai-github-despliegue`. Ese rol solo sube imágenes a ECR `structai-api` y actualiza el código de la función `structai-api`: no toca variables de entorno, permisos ni la URL.
5. Sigue los pasos 3 a 7 de `desplegar.sh`: índice, imagen, prueba local, subida y verificación en producción, con reversión automática. El resumen del job deja la imagen anterior y el comando de reversión.

No hay claves de AWS guardadas en GitHub. Si master avanza mientras el despliegue espera la aprobación, `desplegar.sh` se detiene («HEAD no es origin/master») y hay que lanzarlo otra vez.

### Preparación (una sola vez)

```bash
aws login                                                # administrador, por última vez para esto
bash infra/aws/crear_rol_oidc.sh                         # proveedor OIDC + rol mínimo; imprime el ARN
bash infra/aws/preparar_entorno_github.sh <ARN del rol>  # environment produccion (revisor, solo master) + variable
```

Para quitarlo: `bash infra/aws/crear_rol_oidc.sh --quitar` borra el rol, y desde ese momento el workflow ya no puede desplegar.

## Desplegar desde la PC (respaldo)

```bash
git fetch origin && git worktree add ../structai-deploy-$(date +%F) origin/master
cd ../structai-deploy-$(date +%F)
aws login            # sesión de la consola; nadie copia claves
bash infra/aws/desplegar.sh
```

El script hace siete pasos y se detiene en el primero que falle:

1. Verifica requisitos y que el árbol esté limpio en `origin/master`.
2. Corre las pruebas mínimas.
3. Actualiza el índice RAG local. En una máquina nueva parte del que trae la imagen de producción (`indice_desde_ecr.py`). La base calcula una huella del contenido (`huella_indice_rag`) y solo si cambió se descargan las tablas, unos 70 MB comprimidos del cupo de transferencia. Después verifica su sha256.
4. Construye la imagen.
5. **La prueba en local** con sistema de archivos de solo lectura y usuario sin privilegios, igual que en Lambda.
6. La sube a ECR y actualiza la función.
7. Repite la verificación **contra producción**. Si falla, **revierte sola** a la imagen anterior.

## Mantener caliente (2026-12-11)

Un contenedor nuevo tardaba unos 100 s en la primera consulta: importaba torch y cargaba el modelo de embeddings, el índice RAG y el enrutador. Groq, en cambio, tardaba 2 s. `bash infra/aws/mantener_caliente.sh` crea una regla de EventBridge que invoca la función cada 5 minutos. Lambda Web Adapter entrega ese evento a `POST /events`, que deja todo cargado y actualiza las noticias como mucho cada 3 horas. Solo se calienta **un** contenedor: dos consultas simultáneas pueden caer en uno frío. `--quitar` borra la regla.

Variables opcionales:

| Variable | Para qué |
|---|---|
| `ENV_API` | Ruta del `.env` con las credenciales de Supabase para el índice. Por defecto, el del clon principal. Nunca se imprime |
| `SIN_INDICE_RAG=1` | Construir sin índice local. Solo en emergencias: cada consulta irá a las RPC de Supabase |
| `PY` | Python con httpx, python-dotenv, numpy y pytest; por defecto `python`. En la PC de desarrollo, el entorno de `apps/api` |
| `TOKEN_PRUEBA` | JWT de Supabase para las llamadas reales de la condición 4 (`llamadas_reales.py`). Sin él no se atesta la condición |
| `PERMITIR_RAMA=1` | Desplegar algo que no es `origin/master`. Debe quedar dicho en el issue |

## Variables de entorno de la función

Se cargan desde `apps/api/.env` **sin imprimirlas**. Para eso se arma un JSON temporal, se pasa a `update-function-configuration` y se borra. Hoy están configuradas:
- `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_JWT_SECRET`;
- `GROQ_API_KEY`, `OPENAI_API_KEY`;
- `XFF_SALTOS_CONFIABLES=1`.

La última es necesaria porque la Function URL reemplaza `X-Forwarded-For` por la IP real del cliente; sin ella, todos los anónimos compartían un solo cupo del límite de tasa. Las variables pendientes, como Sentry, están en #665.

## Revertir

El script imprime al final el comando con la imagen anterior:

```bash
aws lambda update-function-code --region us-east-2 --function-name structai-api --image-uri <ImageUri anterior>
```

## Límites que hay que tener presentes (#665)

- **Arranque en frío:** unos 18 s. Carga torch y los modelos de embeddings y de reordenamiento, que vienen dentro de la imagen (`HF_HUB_OFFLINE=1`).
- **Tiempo máximo:** 120 s por petición; Lambda permite hasta 900 s. Las respuestas de una Function URL no pueden pasar de 6 MB.
- **Tareas en segundo plano:** las de `asyncio.create_task` (el ciclo de noticias) se congelan entre invocaciones.
- **Concurrencia de la cuenta:** 10. No hay margen para reservar concurrencia.
