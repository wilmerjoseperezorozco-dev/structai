# Schema de Supabase — StructAI

Proyecto Supabase: `zuiwdtwkahkrrnnatniy` ("StructAI"). Este documento se
generó por introspección directa contra la base de datos real (no a mano)
el **2026-08-20**, como parte de cerrar el drift entre el repo y la base de
datos de producción (ver `migrations/README.md` para el historial completo
de cómo se llegó a este estado). Las migraciones reales, con SQL exacto,
viven en `migrations/*.sql` — este archivo es un resumen legible, no la
fuente de la verdad (la fuente de la verdad es la base de datos y las
migraciones versionadas).

**Nota de mantenimiento**: los conteos de filas de abajo son un snapshot del
2026-08-20 — van a quedar desactualizados con el tiempo, por diseño (no se
actualizan a mano en cada sesión). Para el estado real y en vivo, usar el
endpoint público `GET /data-status` de `apps/api` en vez de este documento.

Para el significado columna por columna de las 4 tablas del corpus RAG
(`nsr10_chunks`/`ntc_chunks`/`motor_chunks`/`normas_registro`) y la
convención real de `id` de `nsr10_chunks`, ver `docs/CATALOGO_DATOS.md`
— este documento cubre tablas/RLS/RPC, ese otro cubre columnas/ids.

## Tablas principales

### Corpus RAG (normativa, público de solo lectura)

| Tabla | Filas (2026-08-20) | RLS | Propósito |
|---|---:|---|---|
| `nsr10_chunks` | 1.010 | SELECT público + ALL service_role | Chunks verbatim/resumen de NSR-10 (Títulos A-K), con `embedding vector(384)` |
| `ntc_chunks` | 294 | SELECT público + ALL service_role | Normas técnicas colombianas (NTC) + SGSST (Decreto 1072, Ley 1562, Res. 0312) |
| `motor_chunks` | 4.060 | SELECT público | Corpus propio por motor (AquAI/RAS 2000, GeoPot, Vías/INVIAS, Gerencia) |
| `normas_registro` | 63 | SELECT público + ALL service_role | Metadatos de vigencia/fuente por norma — no contenido, trazabilidad |

### Base de precios (público de solo lectura)

| Tabla | Filas | Propósito |
|---|---:|---|
| `apu_precios_referencia` | 4.566 | Actividades con precio de referencia (precios de referencia, contratos reales, INVIAS, IAD MIPYMES) |
| `apu_insumos_referencia` | 10.281 | Insumos (material/mano de obra/equipo) desglosados por actividad |
| `apu_proveedores_catalogo` | 24 | SKU con precio verificado, proveedores locales del Atlántico (Homecenter, Ferretería Samir) |
| `apu_proveedores_nacional` | 78 | Proveedores mipyme reales a nivel nacional (IAD MIPYMES, Colombia Compra Eficiente) |
| `apu_items_nacional` | 1.754 | Catálogo de materiales del IAD MIPYMES (item_no como PK estable) |
| `apu_precios_nacional_detalle` | 114.616 | Precio individual por proveedor nacional × item — permite comparar, no solo mediana |

### Datos de usuario (RLS por `auth.uid()`, CRUD completo)

| Tabla | Propósito |
|---|---|
| `profiles` | Perfil + plan (free/pro/enterprise) + role (user/admin, agregado 2026-08-26) + contador de consultas del mes. `plan_vence` (2026-12-23): fin del período pagado; `null` = no vence. Solo lo escribe el servicio |
| `apu_calculations` | Historial de cálculos APU guardados por el usuario |
| `consultas_history` | Historial de chat (RAG) por usuario |
| `consultas` | (legado/en desuso — 0 filas; política pública de lectura para `authenticated` cerrada 2026-08-25 en repaso de RLS, ver migración `cerrar_lectura_publica_tabla_consultas_legado`) |
| `plan_analyses` | Análisis de planos subidos (motor de detección) |
| `compliance_checks` | Verificaciones de cumplimiento normativo |
| `agent_results` | Resultados de agentes/automatizaciones |
| `aquai_proyectos`, `geopot_proyectos`, `vias_proyectos`, `gerencia_proyectos` | Proyectos guardados por motor, uno por dominio |
| `proyectos` | Tabla paraguas agregada 2026-09-16 (migración `proyectos_umbrella_municipio`): agrupa proyectos de un mismo usuario en varios motores bajo un mismo sitio físico + `municipio` (texto libre, mismo criterio que `sgc_amenaza_sismica_municipios`). Vínculo opcional vía `proyecto_id` en cada tabla de motor de arriba — con FK real en geopot/vias/gerencia, **sin FK** en `aquai_proyectos` (ese motor está diseñado para ser separable, ver su migración original). Preparación de esquema para un futuro batch de análisis cruzado (precios+norma+clima) que hoy NO se construyó — verificado con `count(*)` que las 4 tablas de motor tienen 0 filas reales, no hay uso todavía que justifique el batch en sí. |
| `precio_submissions` | Agregada 2026-09-16 (migración `precio_submissions`, idea 4 del roadmap): reportes de precio crowdsourced desde `apps/native`. **Solo esquema — idea 4 se pausó inmediatamente después**, no hay pantalla de captura ni foto/QR/cifrado/incentivos/agregación construidos todavía. `estado='pendiente'` por defecto (no influye en precios mostrados sin moderación); sin política de UPDATE/DELETE para el usuario (envío inmutable una vez creado). |
| `vulnerabilidad_vivienda_evaluaciones` | Agregada 2026-09-16 (migración `vulnerabilidad_vivienda_evaluaciones`, Fase 1 del issue #51): historial de evaluaciones del checklist AIS (15 criterios ponderados, Título E NSR-10) calculadas por `packages/motor-vulnerabilidad-vivienda`. RLS con CRUD completo por `user_id` (mismo patrón que `apu_calculations`). **Esquema listo, sin endpoint de guardado todavía** — `/vulnerabilidad-vivienda/evaluar` calcula y devuelve el resultado pero no lo persiste; conectar un endpoint de guardado queda como siguiente paso, no construido en esta misma sesión. |
| `proyecto_artefactos` | Agregada 2026-11-09 (migración `proyecto_artefactos`, issue #150): artefactos versionados del DAG de proyecto (resultado de cada motor con id SHA-256 derivado de versión de motor, norma, parámetros y artefactos de entrada; `hash_contenido`, `entradas` como linaje, `estado` vigente/obsoleto). PK `(user_id, id)` porque dos usuarios con el mismo proyecto obtienen el mismo id. `resultado_texto` es la serialización canónica sobre la que se calcula el hash; `resultado` (jsonb) es solo para consultar. RLS con CRUD por `user_id`. La escribe `POST /proyecto/estructural` con la clave de servicio. |
| `cupos_mensuales` | Consumo del mes por usuario y recurso (`apu`, `chat`, `voz`). Lo reserva `reservar_cupo()` de forma atómica |
| `pagos` | Cobros del plan Pro con Wompi (`20261223090000_pagos_wompi.sql`). El usuario solo lee los suyos; crea la API y resuelve `aplicar_pago_wompi()`. Si se borra la cuenta, la fila queda sin `user_id` |
| `bitacora_notas` | Bitácora de obra (`20261223150000_bitacora_voz.sql`). La web escribe con la sesión del usuario y permisos por columna; máximo 5.000 notas por cuenta. `fotos` guarda hasta 6 ids. El audio no se guarda |

### Archivos (Storage)

| Depósito | Propósito |
|---|---|
| `bitacora` | Privado. Fotos JPEG de hasta 700 KB en `<usuario>/<id>.jpg`; cada quien ve, sube y borra solo las suyas. Tope por cuenta en `bitacora_cabe_otra_foto()`: 50 gratis, 500 Pro, 5.000 Enterprise |

### Otros

| Tabla | Filas | Propósito |
|---|---:|---|
| `noticias_relevantes` | 988 | Titular+resumen+link de noticias (sismos/normativa) vía Google News RSS — nunca el artículo completo |
| `profiles_audit_log` | — (nueva, 2026-09-02) | Auditoría real de cambios a `profiles.plan`/`profiles.role`, capturada por trigger a nivel de Postgres (`log_profile_plan_role_change()`, `AFTER UPDATE` en `profiles`) — funciona sin importar si el cambio vino de la API, el panel de Supabase, o SQL directo. `changed_by` (`auth.uid()`) queda `NULL` cuando el cambio se hizo sin contexto de sesión autenticada (service_role/SQL Editor) — limitación real, documentada. Solo lectura para `role='admin'` vía RLS; sin política de escritura para `authenticated`/`anon` (solo el trigger, `SECURITY DEFINER`, con `EXECUTE` revocado explícitamente de `public`/`anon`/`authenticated` tras un hallazgo real del advisor de seguridad de Supabase que lo dejaba invocable directo vía RPC). |

## Índices de búsqueda

Búsqueda semántica (`nsr10_chunks`, `ntc_chunks`) usa **exact KNN** contra
`embedding vector(384)` (operador `<=>`, sin índice `ivfflat`) — el índice
aproximado que existía se eliminó el 2026-08-20 por recall bajo (ver
migración `drop_ivfflat_indexes_low_recall`); con el volumen actual de estas
tablas, un `seq scan` exacto es del orden de milisegundos y garantiza
recall 100%.

Búsqueda de precios (`apu_precios_referencia`, `apu_insumos_referencia`,
`apu_proveedores_catalogo`, `apu_items_nacional`) usa **texto completo en
español + trigram** (`gin (to_tsvector('spanish', ...))` + `gin (... 
gin_trgm_ops)`), no embeddings — más preciso para nombres de materiales
exactos que similitud semántica.

## Funciones / RPC principales

| Función | Uso |
|---|---|
| `match_nsr10_chunks(query_embedding, match_count, filter_caps, min_similarity)` | Búsqueda semántica sobre `nsr10_chunks` |
| `search_knowledge(...)` (2 overloads) | Búsqueda híbrida RRF sobre `nsr10_chunks`+`ntc_chunks`+`motor_chunks` — el overload con `p_motor` (el que llama `search()` en `rag_multi_norma.py`) usa lexemas con OR (`unnest(to_tsvector(...))` + `string_agg`, fix `20260809114440_fix_search_knowledge_or_tsquery.sql`), no `plainto_tsquery` AND-estricto |
| `match_peru_e030_chunks(...)` / `search_knowledge_peru_e030(...)` | Ídem para `peru_e030_chunks` — la segunda es la híbrida (RRF, OR lematizado vía `plainto_tsquery` reescrito a `\|`). Wireada al chat real desde 2026-08-25 — `rag_multi_norma.search_peru_e030()` la llama (motor `peru_e030`, ver `MOTOR_KEYWORD_MAP`/`ask_delegado()`) |
| `match_ecuador_nec_se_ds_chunks(...)` / `search_knowledge_ecuador_nec_se_ds(...)` | Ídem para `ecuador_nec_se_ds_chunks`. Wireada al chat real desde 2026-08-25 — `rag_multi_norma.search_ecuador_nec_se_ds()` (motor `ecuador_nec_se_ds`) |
| `search_nsr10_fulltext(query_text, match_count, filter_caps)` | Búsqueda de texto completo (respaldo/complemento de la semántica) |
| `buscar_precios_apu(p_query, p_limit)` | Búsqueda de precios (4 fuentes: actividades, insumos, proveedores locales, proveedores nacionales) |
| `save_apu_calculation(...)`, `save_consulta(...)`, `save_plan_analysis(...)` | Persistencia de historial por usuario |
| `handle_new_user()` | Trigger: crea fila en `profiles` al registrarse un usuario nuevo |
| `set_updated_at()` | Trigger genérico de `updated_at` |
| `log_profile_plan_role_change()` | Trigger (`AFTER UPDATE` en `profiles`, `SECURITY DEFINER`, `EXECUTE` revocado de roles públicos): registra en `profiles_audit_log` cualquier cambio real a `plan`/`role`, agregado 2026-09-02 |
| `reservar_cupo(p_user, p_recurso, p_limite, p_cantidad)` | Descuenta del cupo mensual y devuelve cuánto otorgó |
| `aplicar_pago_wompi(...)` | Aplica el aviso firmado de Wompi y cambia el plan en la misma transacción; repetir el aviso no suma días. Solo `service_role` |
| `huella_indice_rag(p_tabla)` | md5 y número de filas de lo que forma el índice RAG, calculados en la base. El despliegue los compara para no descargar tablas que no cambiaron. Solo lee; solo `service_role` |
| `bitacora_cabe_otra_foto()` | Dice si quien pregunta puede subir otra foto |

## Row Level Security

RLS está **habilitado en todas las tablas de `public`**, sin excepción
(confirmado por introspección, no supuesto). Dos patrones:

1. **Corpus público de solo lectura** (`nsr10_chunks`, `ntc_chunks`,
   `motor_chunks`, `normas_registro`, `apu_*`, `noticias_relevantes`):
   política `SELECT` abierta a cualquiera (incluso sin autenticar), y
   `ALL` reservado a `service_role` para escritura (scripts de ingesta).
2. **Datos por usuario** (`profiles`, `apu_calculations`,
   `consultas_history`, `plan_analyses`, `compliance_checks`,
   `agent_results`, `*_proyectos`): CRUD completo (`SELECT`/`INSERT`/
   `UPDATE`/`DELETE`) filtrado por `auth.uid() = user_id` (o equivalente).
   Toda política de `UPDATE` lleva `USING` **y** `WITH CHECK` con la misma
   condición (repaso de RLS 2026-08-25: 4 tablas — `agent_results`,
   `geopot_proyectos`, `gerencia_proyectos`, `vias_proyectos` — tenían
   `USING` sin `WITH CHECK`, lo que permitía a un usuario reasignar el
   `user_id` de su propia fila; cerrado en la migración
   `agregar_with_check_faltante_en_update_own`, mismo patrón que las demás).

**Re-verificado política por política el 2026-08-26** (introspección directa
de `pg_policies`, no un resumen): el cierre del 2026-08-25 sigue vigente,
ninguna política nueva quedó sin `WITH CHECK`. Tres huecos de *completitud*
(no de seguridad — al faltar la política, esa operación queda denegada por
defecto, no abierta) encontrados y aún sin cerrar, pendientes de decidir si
son intencionales o un olvido:
- `agent_results`: sin política de `DELETE`.
- `compliance_checks`: sin política de `UPDATE`.
- `plan_analyses`: sin política de `UPDATE`.
Si el frontend alguna vez intenta borrar/actualizar una fila de esas tablas,
fallará en silencio (RLS deniega, no lanza error de esquema) — revisar si el
diseño es "estas filas son inmutables una vez creadas" (en cuyo caso está
bien así) o si falta agregar la política, mismo patrón que las demás.

## Cómo mantener esto actualizado

- Cualquier cambio de schema nuevo debe aplicarse vía el MCP de Supabase
  (`apply_migration`) **y además** guardarse como archivo en
  `migrations/` con el mismo patrón `<version>_<nombre>.sql` — así el repo
  deja de acumular drift con la base de datos real.
- Este `SCHEMA.md` es un snapshot, no se regenera automáticamente — se
  actualiza a mano cuando el schema cambie de forma significativa (tabla
  nueva, RLS distinto), no en cada migración menor.
