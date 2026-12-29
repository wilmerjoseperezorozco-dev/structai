# Matriz de madurez por subsistema

Generado por `scripts/inventario/matriz_madurez.py`; no editar a mano. No existe una nota única de «madurez»: cada columna sale de una fuente distinta y se lee por separado.

- **TRL**: escala de niveles de madurez tecnológica. Es **autoevaluado**, sin revisión externa; cada valor lleva su evidencia y el límite que impide subir. «?» = sin atestar (no significa que cumpla).
- **Calidad**: se calcula del repositorio: funciones de prueba, presencia en la matriz de CI y, en motores, contrato `ResultadoMotor`, fallo explícito 422 y límite de tasa.
- **Cobertura de líneas**: medida con `pytest-cov` el 2026-11-09 ([cobertura_medida.json](cobertura_medida.json), `scripts/inventario/cobertura.py`; CI la mide y la muestra en el resumen de cada corrida, sin umbral). Dice qué líneas ejecutan las pruebas, **no** si el cálculo es correcto: la corrección sale de la referencia independiente (condición 1 del registro).
- **Operación**: «en producción verificado» exige la versión desplegada (digest en Lambda) y la llamada real registradas (ver [REGISTRO_MOTORES.md](REGISTRO_MOTORES.md)). «Desplegado, sin verificar» dice que la versión vigente sirve sus rutas, no que su cálculo se haya comprobado allí.
- **Licencias**: la peor clasificación entre las dependencias directas del subsistema ([LICENCIAS_DEPENDENCIAS.md](LICENCIAS_DEPENDENCIAS.md)).

| Subsistema | TRL (autoevaluado) | Calidad de software | Cobertura de líneas | Operación | Licencias (dependencias directas) |
|---|---|---|---|---|---|
| Corpus normativo y consulta con citas (NSR-10, NTC, SG-SST, RAS) | TRL 6 | 136 pruebas · CI sí · job test-api de integración (RAG, límites de tasa, salud) | 95,1 % (solo rag-audit-kit y eval-stats; el pipeline RAG y apps/api no se miden) | en producción | sin verificar (opentelemetry-api) |
| Motor de redes hidráulicas (permanente, periodo extendido, golpe de ariete) | TRL 4 | 117 pruebas · CI sí · contrato/422/límite sí | 95,0 % | desplegado, sin verificar con llamada real | sin dependencias directas declaradas |
| Motor de geotecnia (asentamiento, capacidad portante) | TRL 4 | 172 pruebas · CI sí · contrato/422/límite sí | 98,6 % | desplegado, sin verificar con llamada real | sin dependencias directas declaradas |
| Motor estructural / BIM por visión (InfraCortex, YOLO) | ? | 43 pruebas · CI sí | 90,5 % | desactivado por defecto en producción | sin verificar (opencv-python) |
| Motor `licuacion` | ? | 74 pruebas · CI sí · contrato/422/límite sí | 100,0 % | ? | sin dependencias directas declaradas |
| Motor `concreto` | ? | 754 pruebas · CI sí · contrato/422/límite sí | 96,3 % | ? | sin dependencias directas declaradas |
| Motor `analisis` | ? | 167 pruebas · CI sí · contrato/422/límite sí | 98,4 % | ? | sin dependencias directas declaradas |
| Motor `orquestador_api` | ? | 348 pruebas · CI sí · contrato/422/límite sí | 97,4 % | ? | sin dependencias directas declaradas |

## Evidencia y límites de los TRL atestados

**Corpus normativo y consulta con citas (NSR-10, NTC, SG-SST, RAS).** Piloto en producción (structai.online, AWS Lambda) con métricas medidas y publicadas: RAGAS n = 278, 88,2 % de citas con soporte en el contexto, abstención cuando no hay base; auditoría de cobertura por título con línea base en CI. **Límite:** No se declara TRL 7: falta uso por terceros medido y la revisión técnica independiente de la extracción normativa; los Títulos A y B tienen cierre verbatim parcial (45,6 % y 41,9 %).

**Motor de redes hidráulicas (permanente, periodo extendido, golpe de ariete).** Validado en laboratorio contra Hardy-Cross, soluciones cerradas, scipy y casos de EPANET (Net1, todinitest); golpe de ariete contra Joukowsky; dos revisiones adversarias corregidas. **Límite:** Es validación frente a otro solver y casos analíticos, no contra datos medidos; desplegado en AWS Lambda, pero falta la llamada real contra la versión vigente (condición 4 pendiente, #664).

**Motor de geotecnia (asentamiento, capacidad portante).** REGLAS_MOTORES_DE_CALCULO.md declara que cumple las condiciones 1–3 en su primer corte (atestación heredada, no re-verificada aquí). **Límite:** Desplegado en AWS Lambda desde el 2026-12-09 (la imagen incluye todo master); falta la llamada real contra esa versión (condición 4 pendiente, #664).

## Por qué hoy no se declara TRL 8–9

- **Despliegue manual.** El despliegue a AWS Lambda es manual con un comando; `infra/aws/desplegar.sh` prueba la imagen en local, verifica producción y revierte si falla, pero no hay despliegue continuo.
- **Cobertura normativa incompleta.** Títulos A y B de la NSR-10 con cierre verbatim parcial (45,6 % y 41,9 % de los numerales auditados).
- **Validación externa independiente limitada.** No hay revisión técnica independiente de la extracción normativa por un ingeniero estructural externo; el trabajo de grado aprobado (4,7/5,0) es una evaluación académica, no una validación profesional.
- **Motores sin despliegue verificado.** Ningún motor cumple las cuatro condiciones de «medido a producción»; la condición 4 (llamada real en producción) no está verificada en ninguno. Desde el 9-nov-2026 `motor-concreto` y `orquestador` ya corren en la matriz de CI.
- **Vulnerabilidades de dependencias pendientes.** El 9-nov-2026 había 15 alertas abiertas de Dependabot (6 altas, 7 medias, 2 bajas). El estado vigente es el de la pestaña Security del repositorio.
- **Licencia no reutilizable.** El repositorio es de propiedad del autor y no es de código abierto; `ultralytics` (AGPL-3.0) se retiró en #217 (el detector se entrena con RF-DETR, Apache-2.0) y el CI lo veta.
- **Módulos BIM y de aprendizaje automático experimentales.** InfraCortex (YOLO) y los sustitutos de aprendizaje están desactivados por defecto o sin gobernanza completa.
- **Investigación no equivale a validación profesional.** Los resultados del programa de investigación son señales estadísticas preregistradas; no sustituyen el criterio de un ingeniero responsable.

## Qué no se publica, y por qué

- **Un único badge de madurez o de TRL**: comprime evidencias de naturaleza distinta y no se puede verificar en vivo.
- **Un badge de cobertura**: la cobertura de líneas no mide corrección y no cubre el pipeline RAG ni la API; un badge sugeriría más de lo que prueba.
- **«Seguridad» o «calidad» como sello**: lo comprobable es el estado de alertas de dependencias, la auditoría de CI y las revisiones adversarias documentadas, no un sello.
- **TRL 7 o superior**: exige operación por terceros medida y revisión técnica independiente; hoy no existen.
