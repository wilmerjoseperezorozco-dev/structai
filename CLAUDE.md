# StructAI (construdata) — contexto para quien trabaje aquí con Claude

Este archivo es la **memoria portátil** del proyecto: vive en git, viaja con
el repo, y cualquier sesión de Claude Code que abra este directorio lo carga
automáticamente — sin depender de la memoria privada de una cuenta o máquina
en particular. No reemplaza esa memoria privada (más detallada, con
contexto de negocio y decisiones día a día); la complementa con lo que
cualquiera necesita saber de inmediato para no repetir errores ya resueltos.

## Qué es esto

SaaS PWA (`apps/web`, Next.js) + API (`apps/api`, FastAPI) + Supabase, para
ingenieros civiles y maestros de obra en Colombia. Nombre público: **StructAI**
(marca) — "Construdata" es el nombre interno del repo/código. Lleva la NSR-10
(norma sismo-resistente colombiana) y otras normas técnicas a un RAG
consultable, más una base de precios (APU) con trazabilidad normativa.
Repo público: `wilmerjoseperezorozco-dev/structai`.

## Convenciones establecidas — no las reinventes

**Ingesta de normativa**: cada dominio tiene su carpeta en
`scripts/ingesta/<dominio>/`. El script de carga **se versiona en git**; el
documento fuente (PDF/dump/raw) **nunca** — vive en `scripts/ingesta/<dominio>/raw/`,
ya cubierto por `.gitignore`. Patrón de cada script: cargar `.env` desde
`apps/api/.env`, codificar texto con `sentence-transformers` local
(`paraphrase-multilingual-MiniLM-L12-v2`, 384-dim, sin costo), `upsert` a la
tabla de chunks correspondiente con `on_conflict="id"`. Ver `scripts/README.md`.

**Antes de ingestar CUALQUIER norma por primera vez (o de darla por
vigente)**: buscar explícitamente si existe una versión más reciente o una
resolución/decreto modificatorio, y revisar los issues abiertos del
milestone de ese país/norma — no asumir que el PDF más fácil de encontrar
es el vigente. Esto ya falló dos veces en este proyecto por el mismo motivo
(la advertencia ya estaba escrita en un issue y no se consultó antes de
ingestar la primera vez): la E.030 de Perú se cargó completa con la edición
2019 (RM 043-2019-VIVIENDA) el mismo día que el issue #13 ya advertía sobre
la RM 183-2026-VIVIENDA (mayo 2026, texto renumerado con cambios reales no
cosméticos — ver ese issue y `scripts/ingesta/peru_e030/reemplazo_2026/`).
La verificación de vigencia va ANTES de escribir el primer chunk, no
después de que ya esté sirviendo respuestas en producción.

**Antes de dar un chunk por bueno**: verificar con una consulta de retrieval
real contra la función RPC de búsqueda (`match_<tabla>_chunks`), no solo
confirmar que el `insert`/`upsert` no lanzó error.

**Antes de asumir que falta contenido**: verificar el inventario real en
Supabase (`count(*)`, nunca `list_tables` del MCP — devuelve conteos
estimados/obsoletos, confirmado con `ntc_chunks` mostrando 29 vs. 294 reales)
contra el catálogo maestro. Varias veces este proyecto se asumió un hueco que
ya estaba resuelto — verificar primero evita reauditorías redundantes.

**Heurística de chunks sospechosos**: el prefijo `<Letra>-SEC<N>-*` (visto en
Títulos I, J, E, F) marca sistemáticamente lotes de ingestión antiguos poco
confiables — mal etiquetados, con contenido fabricado, o redundantes con
trabajo verbatim posterior. Si aparece en otro título, verificar contra el
catálogo maestro antes de confiar en él.

**Deprecar sin borrar**: código/datos obsoletos se mueven con `git mv` a una
carpeta `_archivo/` hermana (`archivo.OBSOLETO.ext`) con un `README.md`
explicando el porqué. Nunca `git rm` directo — puede tener valor histórico o
de referencia.

**Honestidad de fuente, siempre verificable**: no se publican cifras o
afirmaciones que no se puedan verificar en vivo (ver `docs/comparacion.md`
como el estándar — cada fila enlaza a algo comprobable). Si un valor no tiene
fuente citable (ej. coeficientes IDF en `motor-aquai/ras2000_tablas.py`), se
marca explícitamente como referencia/no verificado, no se presenta como dato
oficial.

## Respaldo de IA (síntesis LLM)

`packages/construdata/rag_multi_norma.py` — Groq (principal, cuota gratis
200K tokens/día, se agota con uso real) → **OpenAI** (respaldo, `gpt-4o-mini`,
financiado con crédito propio del usuario). NVIDIA NIM se probó como segundo
nivel y se retiró el 2026-08-20 por latencia inconsistente (20s–199s). Los
tres secrets (`GROQ_API_KEY`, `OPENAI_API_KEY`, más los de Supabase) deben
existir tanto en GitHub Actions (Settings → Secrets) como en Google Secret
Manager (producción, proyecto `structai-507113`, región `us-east1`) — son
almacenes separados, confirmar en ambos al rotar o agregar credenciales.

**`GROQ_API_KEY` es la MISMA en CI y en producción** (issue #53,
2026-09-17) — la cuota diaria (200K tokens) resultó ser una ventana móvil
de 24h, no un reset a hora fija, así que cada corrida de la batería de
regresión de CI competía por cuota real de producción. `ci.yml` fuerza
`LLM_FORZAR_OPENAI=true` en el job `test-api`, que hace que
`_llamar_llm_con_respaldo()` salte Groq por completo y use solo OpenAI —
la cuota de Groq de producción queda intacta sin importar cuántas veces
se reintente CI. En producción esta bandera no está seteada (default
`false`), Groq sigue siendo el proveedor principal ahí.

**Desde 2026-11-11 (issue #178) GitHub ya no corre ninguna prueba que
llame a un LLM.** Las 142 marcadas con `@pytest.mark.llm` se omiten en
`ci.yml` (`pytest -m "not llm"`): con OpenAI costaban ~USD 0,13 por
corrida y hubo días con más de 90 push a master, lo que agotaba el
crédito del respaldo de producción. Las corre el proceso nocturno local
del homelab con Ollama: `STRUCTAI_LLM_LOCAL=qwen2.5:7b pytest -m llm`
(ver `apps/api/tests/conftest.py`). **El modelo local nunca va a
producción.** Al agregar una prueba que llame al LLM, marcarla con `llm`.

## Infraestructura de producción (actualizado 2026-12-09)

`apps/api` corre en **AWS Lambda** (`structai-api`, `us-east-2`, imagen de contenedor desde ECR, Function URL
`ilofixetp2wmovcv7lo45v7ww40hqpvy.lambda-url.us-east-2.on.aws`) desde el 2026-12-09 (#651). Se mudó porque la
facturación del proyecto de Google Cloud quedó detenida. Cloud Run (2026-09-01 → 2026-12-09) y DigitalOcean (antes)
están **retirados**: no reactivarlos ni usarlos como referencia de producción. Supabase sigue siendo la base de datos y
Auth; Vercel sirve la web (`NEXT_PUBLIC_API_URL` apunta a la Function URL).

El despliegue es **manual y con un comando**: `bash infra/aws/desplegar.sh` desde un worktree limpio en `origin/master`
(#664). Construye el índice RAG local, prueba la imagen en local como Lambda, la sube, verifica producción y revierte
sola si falla. No hay CI/CD automático: antes de afirmar en un documento público que el despliegue es automático,
verificar que siga siendo cierto. Detalle, recursos y límites (arranque en frío ~18 s, 120 s por petición, respuesta
≤ 6 MB, concurrencia de la cuenta 10) en `infra/aws/README.md`. `infra/gcp/` queda solo como historia.

## Dónde está cada cosa

- `apps/api/main.py` — FastAPI, endpoints públicos (`/ask`, `/data-status`,
  `/health`), motores cargados condicionalmente (`ENABLE_YOLO`,
  `ENABLE_ESTRUCTURAL`) para no arrastrar dependencias pesadas por defecto.
- `packages/motor-*` — motores de dominio (aquai/hidrosanitario, apu/precios,
  deformacion, geopot, vias, gerencia, estructural,
  vulnerabilidad-vivienda), cada uno con tests reales.
- `packages/motor-vulnerabilidad-vivienda` — evaluación de vulnerabilidad
  sísmica de vivienda de mampostería de 1-2 pisos (Título E NSR-10), Fase 1
  del issue #51: checklist ponderado real de 15 criterios de la AIS (2004),
  NO una adaptación de FEMA P-154 (ver Fase 0 del issue). Endpoint dedicado
  `/vulnerabilidad-vivienda/checklist` y `/vulnerabilidad-vivienda/evaluar`;
  también enrutado por `/consultar` vía `rag_multi_norma.py` para preguntas
  de chat sobre el método (el LLM nunca calcula el puntaje, solo explica
  los criterios — el puntaje siempre sale del endpoint determinístico).
- `packages/rag-audit-kit` — auditoría de cobertura de un corpus RAG contra su
  documento fuente (detección de huecos por numeral jerárquico, reportes por
  capítulo, heurística de confianza chunk-vs-fuente), extraída del método ya
  usado a mano título por título en la NSR-10 — domain-agnostic, sin
  dependencias externas. Usarlo (no reinventar el método) antes de auditar
  cualquier título nuevo; ver `scripts/ingesta/generar_baseline_cobertura.py`
  y `scripts/ingesta/verificar_cobertura_baseline.py` (este último corre en
  CI, job `test-cobertura-ingesta`, bloqueando regresiones de cobertura en
  títulos con baseline guardado).
- `packages/construdata/rag_multi_norma.py` — RAG multi-norma + delegador de
  motores + respaldo LLM.
- `packages/construdata/ideam_client.py` — datos abiertos IDEAM (datos.gov.co),
  sin API key. Ojo: el catálogo de estaciones mezcla departamentos con y sin
  tilde en el dato real (Bogotá/Boyacá/Guainía/Nariño/Quindío sí la llevan) —
  `_resolver_departamento()` ya lo resuelve, no reinventar el filtro.
- `infra/supabase/SCHEMA.md` + `infra/supabase/migrations/` — schema real
  documentado y migraciones reconstruidas byte a byte desde
  `supabase_migrations.schema_migrations`.
- `docs/fuentes-normativas.md` — mapa real de qué archivo de Google Drive
  cubre qué Título/página de la NSR-10 (87 PDFs) + estado real de ingesta
  verbatim por título. Consultar ANTES de descargar un PDF de Drive para
  una ingesta nueva, y actualizar en el mismo commit que cierre un título.
- `docs/CATALOGO_DATOS.md` — significado columna por columna de las 4
  tablas del corpus RAG (`nsr10_chunks`/`ntc_chunks`/`motor_chunks`/
  `normas_registro`) y la convención real de `id` de `nsr10_chunks`
  (patrón, sufijos de re-troceo, prefijos especiales) — complementa
  `infra/supabase/SCHEMA.md`, que cubre el resto del schema. Leer ANTES
  de escribir un script de ingesta nuevo o de agrupar/filtrar por
  título en SQL (la columna `capitulo` está confirmada inconsistente,
  no usarla para eso).
- `docs/comparacion.md` — comparación pública StructAI vs. IA genérica.
- `.github/workflows/ci.yml` — lint+build web, tests de los motores, tests
  de integración de `apps/api` sin LLM (`-m "not llm"`); las que llaman a
  un LLM corren solo en el proceso nocturno local con Ollama (#178).
- Roadmap activo: [issues del milestone "Colombia: cobertura nacional y
  visibilidad académica"](https://github.com/wilmerjoseperezorozco-dev/structai/milestone/1).

## Reglas de trabajo con este usuario

- Prioriza verificar sobre asumir — con evidencia real (SQL, retrieval,
  llamadas HTTP en vivo), no "debería funcionar".
- Corregir errores propios explícitamente en el momento en que se detectan,
  no silenciosamente.
- El usuario decide el rumbo del proyecto; no hace falta pedir permiso para
  cada paso técnico intermedio una vez la dirección está clara.
