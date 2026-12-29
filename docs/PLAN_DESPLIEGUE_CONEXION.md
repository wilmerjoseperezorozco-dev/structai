# Plan de conexión y despliegue por oleadas (#1202)

Medido el 2026-12-16 sobre master. Producción sigue en 30dea51 (API en AWS Lambda). Las reglas que este plan aplica son R16–R19 de `docs/PROTOCOLO_CALIDAD.md`.

## 1. Qué está escondido

| Capa | Qué falta | Cuánto | Cómo se mide |
|---|---|---|---|
| Motor → API | Funciones y clases públicas que ningún endpoint alcanza | **291 definiciones, 4.363 líneas** | `python scripts/inventario/integridad.py --detalle` (R16, trinquete en el CI) |
| Hipótesis → API | Hipótesis graduadas a MOTOR sin endpoint | 11 | R12 |
| Regla → código | Reglas de abstención que nadie consulta | 26 de 30 | R13 |
| Router → prueba | Routers sin prueba propia | 3 | R14 |
| API → web | Endpoints sin pantalla (sin contar el alias `/v1`) | **~85 de 144** | Aproximado: rutas de `openapi.json` cuyo texto no aparece en `apps/web/src`. Una pantalla genérica podría cubrir alguno |
| master → producción | Merges sin desplegar desde 30dea51 | Tandas A–D, #1131–#1186, #600 (licuación v2), #1163 (existentes), #1200 (topología) | `git log 30dea51..origin/master` |
| Ramas | Ramas remotas con commits que no están en master | ~85 | Casi todas ya entraron por squash (#404, #1029, #1104, #331…). Lo que no entró está en §5 |

## 2. Oleada 0: desplegar lo que ya está mergeado

**La decisión es del responsable del proyecto.** Lo que lleva: todo lo mergeado desde 30dea51. Antes de desplegar:
1. CI verde en master y `integridad.py --verificar`.
2. Revisar §4 del protocolo: lo que se anuncia está encendido.
3. Después de desplegar: llamada real a 3 endpoints nuevos (licuación v2, existentes y uno de las tandas) y revisar los registros de Lambda.

## 3. Oleadas de conexión (un PR por módulo, §3.9 del protocolo)

Cada PR baja R16 y, cuando aplica, R12 o R13. Al cerrar cada oleada se hace un despliegue candidato, con la misma decisión de la oleada 0.

### Oleada 1: el edificio completo (prioridad A)

| Módulo | Endpoint propuesto | Baja | Estado del cálculo |
|---|---|---|---|
| `motor-analisis/diafragma_r_piso` | `POST /analisis/r-piso` | R16 | CANDIDATA (teoría E): sale con advertencia y abstención en plantas irregulares |
| `motor-analisis/contrato_3d` | `POST /analisis/edificio-3d/espectral`, `/fhe` | R16 y R12 (292A, 242, 322) | Vigente en el orquestador; falta el endpoint |
| `orquestador/diseno_por_pisos` | `POST /orquestador/por-pisos` | R16 | MILP sin optimalidad global declarada |
| `orquestador/cimentacion_edificio_3d`, `transicion_cimentacion_3d` | `POST /orquestador/cimentacion-3d` | R16 | Se compone con `/proyecto` (#150) |
| `motor-concreto/despiece_proyecto` | `POST /concreto/despiece` | R16 | MILP de patrones (kg y COP) |

### Oleada 2: obra y campo

- **Excavación:** `tablestaca_fondo`, `pantalla_multinivel`, `excavacion_apuntalada`, `movimientos_vecinos`, `excavacion_estabilidad` y `excavacion_metricas` (#547).
- **Incendios:** `requisitos`, `soportes`, `contrato_api.hidraulica_red`, `presupuesto`, `trazado` y `bombas` (#336).
- **Topografía:** `motor-topovia/parser` (Leica GSI, Topcon RAW, CSV) y `topovia/engine`. El pavimento flexible de topovia se compara con el de motor-vias antes de exponerlo: dos implementaciones no conviven (R1).
- **Concreto:** `pedestal`, `diseno_zapata_pedestal`, `figuras_acero`, `transporte_acero`, `flota_construccion` y `metricas_refuerzo`.
- **Pilotes y viento:** `motor-pilotes/axial`, y `motor-viento/b6.levantamiento_cubierta`, que sale apagado mientras los anclajes sigan SIN VALIDAR (#341).

### Oleada 3: entregables y datos

- **Cartografía:** `georef`, `dxf_georef`, `ifc_georef` y `capas` (#211). Exportar DXF: `encofrado_dxf` y `muro_exportar`.
- **APU:** `catalogue`, `precios_atipicos`, `recomendador_insumos` y `unidades`. Antes, la decisión pendiente de #210 sobre lo que se promete.
- **Web:** pantallas para los ~85 endpoints sin pantalla, por sector. Primero acero-frío (9), geotecnia (8) y concreto (7).

### Oleada 4: lo nuevo

- **Topología:** F2 de #1195 y #1203, endpoint de catálogo puntal-tensor y luego la OT.
- **Subrogados:** graduación de los de pórtico 3D (#594) y AK-MCS (#307), según #1204.

## 4. Lo que no va al API, a propósito

Está declarado en `PAQUETES_SIN_API_A_PROPOSITO` (`integridad.py`):
- **eval-stats** y **rag-audit-kit**: herramientas de investigación.
- **shared-types**: tipos generados.
- **bim-intelligence**: servidor MCP local. Su extractor IFC se evalúa para BIM en #934.

## 5. Ramas y PR que no están en master

| Rama o PR | Qué es | Propuesta |
|---|---|---|
| `feat/taludes-241` | Motor de taludes, v1–v3 NO PASAN | Sigue ESTACIONADO por decisión del responsable |
| #341 `feat/viento-anclajes-cubierta` | Cubierta liviana y anclajes, SIN VALIDAR | Borrador hasta validar |
| #286, #287, #288 y `eval/destilacion-e4` | Experimentos RAG y destilación | Rama de investigación; no van al API |
| #405 | Reintento y costo del respaldo LLM | Revisar y mergear o cerrar (#255) |
| #343, #345, #346, #1069, #1081, #533, #614 | Pendientes ya conocidos | Cada uno espera su decisión anotada en el PR |
| Dependabot (≈20 PR) | Actualizaciones | Un lote mensual (R18) |
| ~70 ramas remotas ya absorbidas por squash | Sin trabajo pendiente | Borrarlas, **con la confirmación del responsable** |

## 6. Cómo se sabe que terminó

- R16 en 0, o solo con lo declarado a propósito.
- R12 en 0.
- R13 bajando en cada oleada.
- Cada sector con su pantalla, o el motivo escrito para no tenerla.
- Producción en el commit de la última oleada, con §4 del protocolo revisado.
