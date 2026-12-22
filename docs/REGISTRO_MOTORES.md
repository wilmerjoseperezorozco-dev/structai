# Registro de motores medidos a producción

Generado por `scripts/inventario/registro_motores.py`; no editar a mano. Criterio: sección «Criterio de motor «medido a producción»» de [REGLAS_MOTORES_DE_CALCULO.md](REGLAS_MOTORES_DE_CALCULO.md).

1. Pruebas rojo→verde contra referencia independiente · 2. Revisión adversaria corregida · 3. Contrato, 422 y límite de tasa · 4. Desplegado en producción (AWS Lambda) y verificado con llamada real.

**Cómo se llenan las celdas.** La condición 3 se deduce del árbol del código de cada router: el límite de tasa debe decorar la función del endpoint y el 422 debe lanzarse en ella o en una función del mismo router que llama; comentarios y docstrings no cuentan, y la validación automática del esquema tampoco. No se ejecuta la ruta. Las condiciones 1, 2 y 4 no se pueden deducir: se atestiguan con evidencia en [registro_motores.json](registro_motores.json). «?» significa sin atestar, **no** que cumpla; «no» significa que se comprobó que no cumple.

**Estado: 0 de 14 motores inventariados cumplen las cuatro condiciones.** Para conectar el DAG de `packages/dag-proyecto` se requieren 10: faltan 10, el DAG sigue sin conectarse.

| Motor (router) | Paquete | 1 | 2 | 3 | 4 | Pruebas paquete / router | CI | Endpoints |
|---|---|---|---|---|---|---|---|---|
| `acero_frio` | `motor-acero-frio` | ? | ? | sí | ? | 75 / 16 | sí | POST /acero-frio/perfil-c/propiedades, POST /acero-frio/perfil-c/flexion, POST /acero-frio/perfil-c/viga, POST /acero-frio/perfil-c/compresion, POST /acero-frio/perfil-c/tension, POST /acero-frio/perfil-c/flexocompresion, POST /acero-frio/perfil-c/flexotension, POST /acero-frio/perfil-c/arrugamiento |
| `analisis` | `motor-analisis` | ? | ? | sí | ? | 156 / 14 | sí | POST /analisis/portico, POST /analisis/trabajo-virtual, POST /analisis/metodo-fuerzas, POST /analisis/cross, POST /analisis/lineas-influencia, POST /analisis/cargas-tributarias, POST /analisis/r-piso, POST /analisis/edificio-3d/fhe, POST /analisis/edificio-3d/espectral |
| `aquai` | `motor-aquai` | ? | ? | no | no | 171 / 15 | sí | POST /aquai/poblacion, POST /aquai/caudales, POST /aquai/hidraulica, POST /aquai/hidrologia, POST /aquai/hidrologia/caudal-regional, POST /aquai/verificar/res0330, GET /aquai/hidrologia/estaciones-ideam, GET /aquai/hidrologia/precipitacion-ideam, GET /aquai/hidrologia/caudal-ideam, POST /aquai/hidraulica/manning, POST /aquai/hidraulica/ariete, POST /aquai/hidraulica/bombeo, POST /aquai/saneamiento/ptap, POST /aquai/saneamiento/ptar, POST /aquai/saneamiento/lagunas, POST /aquai/tarifas/calcular, POST /aquai/sui/reporte, POST /aquai/reporte/memoria |
| `concreto` | `motor-concreto` | ? | ? | sí | ? | 672 / 26 | sí | POST /concreto/zapata, POST /concreto/talud, POST /concreto/viga, POST /concreto/columna, POST /concreto/losa-una-direccion, POST /concreto/losa-dos-direcciones, POST /concreto/columna-biaxial, POST /concreto/despiece, POST /concreto/tablestaca, POST /concreto/pantalla-multinivel, POST /concreto/excavacion-vecinos, POST /concreto/pedestal, POST /concreto/figuras-acero, POST /concreto/transporte-acero |
| `estructural` | `motor-estructural` | ? | ? | sí | ? | 42 / 5 | sí | POST /estructural/analizar-nudo, POST /estructural/inspeccion-estribos |
| `exploracion` | `motor-exploracion` | ? | ? | sí | ? | 27 / 6 | sí | POST /exploracion/pre-diseno |
| `geotecnia` | `motor-geotecnia` | sí | sí | sí | no | 152 / 13 | sí | POST /geotecnia/asentamiento, POST /geotecnia/portante, POST /geotecnia/asentamiento-total, POST /geotecnia/diferencial, POST /geotecnia/multicapa, POST /geotecnia/asentamiento-montecarlo, POST /geotecnia/portante-excentrica |
| `incendios` | `motor-incendios` | ? | ? | sí | ? | 121 / 6 | sí | POST /incendios/hidraulica |
| `licuacion` | `motor-licuacion` | ? | ? | sí | no | 74 / 8 | sí | POST /licuacion/spt |
| `orquestador_api` | `orquestador` | ? | ? | sí | ? | 315 / 9 | sí | POST /orquestador/portico-integral, POST /orquestador/portico-pareto, POST /orquestador/edificio-3d/diseno, POST /orquestador/edificio-3d/cimentacion, POST /orquestador/portico-por-pisos, POST /orquestador/portico-punta-a-punta |
| `pilotes` | `motor-pilotes` | ? | ? | sí | ? | 76 / 5 | sí | POST /pilotes/capacidad, POST /pilotes/asentamiento |
| `redes` | `motor-redes` | sí | sí | sí | no | 115 / 11 | sí | POST /redes/permanente, POST /redes/periodo, POST /redes/ariete |
| `topovia` | `motor-topovia` | ? | ? | sí | ? | 40 / 11 | sí | POST /topovia/poligonal-cerrada, POST /topovia/volumenes, POST /topovia/curva-circular |
| `viento` | `motor-viento` | ? | ? | sí | ? | 36 / 5 | sí | POST /viento/presiones-componentes |

El conteo de pruebas son funciones `test_*`; una prueba parametrizada cuenta una vez.

## Evidencia atestada

### `aquai`
- condicion 4: Pendiente de re-verificar en AWS Lambda (#664): la llamada real anterior fue contra una revisión de Cloud Run que ya no sirve tráfico.
- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en POST /aquai/verificar/res0330, GET /aquai/hidrologia/estaciones-ideam, GET /aquai/hidrologia/precipitacion-ideam, GET /aquai/hidrologia/caudal-ideam

### `geotecnia`
- condicion 1: docs/REGLAS_MOTORES_DE_CALCULO.md declara que motor-geotecnia cumple 1–3 en su primer corte. Atestación heredada de ese documento; no re-verificada en esta revisión.
- condicion 2: Mismo documento (cumple 1–3). Atestación heredada; no re-verificada en esta revisión.
- condicion 4: Pendiente de re-verificar en AWS Lambda (#664): la llamada real anterior fue contra una revisión de Cloud Run que ya no sirve tráfico.

### `licuacion`
- condicion 4: Pendiente de re-verificar en AWS Lambda (#664): la llamada real anterior fue contra una revisión de Cloud Run que ya no sirve tráfico. Además, la licuación usa por defecto el método v2 (Boulanger e Idriss 2014) desde el 2026-12-07 (#600): la llamada de 2026-11-16 fue con v1.

### `redes`
- condicion 1: docs/VALIDACION_REDES_EPANET_2026-11.md y packages/motor-redes/tests/test_validacion_epanet.py: Hardy-Cross, soluciones cerradas, scipy y casos EPANET (Net1, todinitest); golpe de ariete contra Joukowsky y onda cuadrada. Es validación frente a otro solver y a casos analíticos, no contra datos medidos.
- condicion 2: Dos revisiones adversarias (solver permanente; bombas, válvulas y periodo extendido) corregidas en el commit 3160c9a; pruebas en packages/motor-redes/tests/test_revision2.py.
- condicion 4: Pendiente de re-verificar en AWS Lambda (#664): la llamada real anterior fue contra una revisión de Cloud Run que ya no sirve tráfico.
