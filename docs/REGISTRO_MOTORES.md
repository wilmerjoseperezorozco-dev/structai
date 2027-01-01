# Registro de motores medidos a producción

Generado por `scripts/inventario/registro_motores.py`; no editar a mano. Criterio: sección «Criterio de motor «medido a producción»» de [REGLAS_MOTORES_DE_CALCULO.md](REGLAS_MOTORES_DE_CALCULO.md).

1. Pruebas rojo→verde contra referencia independiente · 2. Revisión adversaria corregida · 3. Contrato, 422 y límite de tasa · 4. Desplegado en producción (AWS Lambda) y verificado con llamada real.

**Cómo se llenan las celdas.** La condición 3 se deduce del árbol del código de cada router: el límite de tasa debe decorar la función del endpoint y el 422 debe lanzarse en ella o en una función del mismo router que llama; comentarios y docstrings no cuentan, y la validación automática del esquema tampoco. No se ejecuta la ruta. Las condiciones 1, 2 y 4 no se pueden deducir: se atestiguan con evidencia en [registro_motores.json](registro_motores.json). «?» significa sin atestar, **no** que cumpla; «no» significa que se comprobó que no cumple; «pendiente», que falta comprobarlo en la versión vigente (#1180).

**Estado: 0 de 31 motores inventariados cumplen las cuatro condiciones.** Para conectar el DAG de `packages/dag-proyecto` se requieren 10: faltan 10, el DAG sigue sin conectarse.

| Motor (router) | Paquete | 1 | 2 | 3 | 4 | Pruebas paquete / router | CI | Endpoints |
|---|---|---|---|---|---|---|---|---|
| `acero_frio` | `motor-acero-frio` | ? | ? | sí | ? | 78 / 16 | sí | POST /acero-frio/perfil-c/propiedades, POST /acero-frio/perfil-c/flexion, POST /acero-frio/perfil-c/viga, POST /acero-frio/perfil-c/compresion, POST /acero-frio/perfil-c/tension, POST /acero-frio/perfil-c/flexocompresion, POST /acero-frio/perfil-c/flexotension, POST /acero-frio/perfil-c/arrugamiento |
| `analisis` | `motor-analisis` | ? | ? | sí | ? | 191 / 14 | sí | POST /analisis/portico, POST /analisis/trabajo-virtual, POST /analisis/metodo-fuerzas, POST /analisis/cross, POST /analisis/lineas-influencia, POST /analisis/cargas-tributarias, POST /analisis/r-piso, POST /analisis/edificio-3d/fhe, POST /analisis/edificio-3d/espectral |
| `apu_parejas` | `motor-apu` | ? | ? | sí | ? | 129 / 2 | sí | POST /apu/parejas-criticas |
| `aquai` | `motor-aquai` | ? | ? | no | pendiente | 253 / 15 | sí | POST /aquai/poblacion, POST /aquai/caudales, POST /aquai/hidraulica, POST /aquai/hidrologia, POST /aquai/hidrologia/caudal-regional, POST /aquai/hidrologia/caudal-minimo, POST /aquai/verificar/res0330, GET /aquai/hidrologia/estaciones-ideam, GET /aquai/hidrologia/precipitacion-ideam, GET /aquai/hidrologia/caudal-ideam, POST /aquai/hidraulica/manning, POST /aquai/hidraulica/ariete, POST /aquai/hidraulica/bombeo, POST /aquai/saneamiento/ptap, POST /aquai/saneamiento/ptar, POST /aquai/saneamiento/lagunas, POST /aquai/tarifas/calcular, POST /aquai/sui/reporte, POST /aquai/reporte/memoria |
| `cargas` | `motor-cargas` | ? | ? | no | ? | 31 / 6 | sí | GET /cargas/tablas, POST /cargas/avaluo |
| `concreto` | `motor-concreto` | ? | ? | sí | ? | 772 / 26 | sí | POST /concreto/zapata, POST /concreto/talud, POST /concreto/viga, POST /concreto/columna, POST /concreto/losa-una-direccion, POST /concreto/losa-dos-direcciones, POST /concreto/columna-biaxial, POST /concreto/despiece, POST /concreto/tablestaca, POST /concreto/muro-contencion, POST /concreto/pantalla-multinivel, POST /concreto/excavacion-vecinos, POST /concreto/pedestal, POST /concreto/figuras-acero, POST /concreto/transporte-acero, POST /concreto/losa-nervada, POST /concreto/losa-sobre-vigas, POST /concreto/losa-colaborante, POST /concreto/losa-clasificacion, POST /concreto/losa-flecha, POST /concreto/losa-abertura, POST /concreto/losa-placa, POST /concreto/embebidos |
| `dinamica` | `motor-dinamica` | ? | ? | sí | ? | 53 / 9 | sí | POST /dinamica/vibracion-libre, POST /dinamica/armonica, POST /dinamica/carga-general, POST /dinamica/integracion, POST /dinamica/espectro, POST /dinamica/edificio-cortante, POST /dinamica/elastoplastico |
| `escombros` | `motor-escombros` | ? | ? | sí | ? | 23 / 0 | sí | POST /escombros/estrategia |
| `estatica` | `motor-estatica` | ? | ? | sí | ? | 65 / 12 | sí | POST /estatica/cuerpos-rigidos, POST /estatica/armadura, POST /estatica/armadura-espacial, POST /estatica/cable, POST /estatica/seccion, POST /estatica/cuerpo-3d, POST /estatica/friccion |
| `estructural` | `motor-estructural` | ? | ? | sí | ? | 50 / 6 | sí | POST /estructural/analizar-nudo, POST /estructural/inspeccion-estribos |
| `existentes` | `motor-existentes` | ? | ? | sí | ? | 20 / 2 | sí | POST /existentes/evaluacion |
| `exploracion` | `motor-exploracion` | ? | ? | sí | ? | 34 / 6 | sí | POST /exploracion/pre-diseno |
| `fluidos` | `motor-fluidos` | ? | ? | sí | ? | 43 / 9 | sí | POST /fluidos/presion, POST /fluidos/compuerta, POST /fluidos/energia, POST /fluidos/momento, POST /fluidos/manometro, POST /fluidos/plano-inclinado, POST /fluidos/superficie-curva, POST /fluidos/flotacion, POST /fluidos/aceleracion, POST /fluidos/codo, POST /fluidos/tuberia, POST /fluidos/medidor-presion, POST /fluidos/orificio, POST /fluidos/vertedero, POST /fluidos/compuerta-fondo, POST /fluidos/agua, POST /fluidos/buckingham, POST /fluidos/similitud, POST /fluidos/chorro |
| `geometria` | `motor-geometria` | ? | ? | sí | ? | 29 / 4 | sí | POST /geometria/angulo, POST /geometria/triangulo, POST /geometria/semejanza, POST /geometria/componentes |
| `geopot` | `motor-geopot` | ? | ? | no | ? | 207 / 17 | sí | POST /geopot/sismica, POST /geopot/espectro, GET /geopot/sismica/resumen, POST /geopot/laboratorio/concreto, POST /geopot/laboratorio/suelos/uscs, POST /geopot/laboratorio/suelos/aashto, POST /geopot/laboratorio/suelos/proctor, POST /geopot/laboratorio/suelos/cbr, POST /geopot/laboratorio/suelos/granulometria, POST /geopot/laboratorio/suelos/corte-directo, POST /geopot/laboratorio/suelos/triaxial, POST /geopot/laboratorio/suelos/consolidacion, POST /geopot/tierras/estados-volumetricos, POST /geopot/laboratorio/agregados/grueso, POST /geopot/laboratorio/agregados/fino, POST /geopot/laboratorio/mezcla |
| `geotecnia` | `motor-geotecnia` | sí | sí | sí | pendiente | 212 / 13 | sí | POST /geotecnia/asentamiento, POST /geotecnia/portante, POST /geotecnia/asentamiento-total, POST /geotecnia/diferencial, POST /geotecnia/multicapa, POST /geotecnia/asentamiento-montecarlo, POST /geotecnia/portante-excentrica |
| `gerencia` | `motor-gerencia` | ? | ? | no | ? | 101 / 12 | sí | GET /gerencia/glosario, POST /gerencia/evm/snapshot, POST /gerencia/evm/portafolio, POST /gerencia/ml/riesgo, POST /gerencia/ml/forecast, POST /gerencia/ml/fecha-termino, POST /gerencia/ml/anomalias, POST /gerencia/ml/correlacion, POST /gerencia/programacion/cpm, GET /gerencia/programacion/festivos/{anio}, POST /gerencia/economia/tasas, POST /gerencia/economia/alternativas, POST /gerencia/economia/sensibilidad, POST /gerencia/economia/depreciacion, POST /gerencia/obra/flujo-caja, POST /gerencia/obra/recursos |
| `incendios` | `motor-incendios` | ? | ? | sí | ? | 148 / 6 | sí | POST /incendios/hidraulica |
| `licuacion` | `motor-licuacion` | ? | ? | sí | pendiente | 94 / 8 | sí | POST /licuacion/spt |
| `numerico` | `motor-numerico` | ? | ? | no | ? | 22 / 2 | sí | GET /numerico/familias, POST /numerico/caso |
| `orquestador_api` | `orquestador` | ? | ? | sí | ? | 370 / 9 | sí | POST /orquestador/portico-integral, POST /orquestador/portico-pareto, POST /orquestador/edificio-3d/diseno, POST /orquestador/edificio-3d/cimentacion, POST /orquestador/portico-por-pisos, POST /orquestador/portico-punta-a-punta |
| `pilotes` | `motor-pilotes` | ? | ? | sí | ? | 93 / 5 | sí | POST /pilotes/capacidad, POST /pilotes/asentamiento |
| `priorizacion` | `motor-priorizacion` | ? | ? | sí | ? | 54 / 0 | sí | POST /priorizacion/vivienda |
| `proyecto` | `dag-proyecto` | ? | ? | sí | ? | 72 / 10 | sí | POST /proyecto/estructural |
| `redes` | `motor-redes` | sí | sí | sí | pendiente | 133 / 11 | sí | POST /redes/permanente, POST /redes/periodo, POST /redes/ariete |
| `resistencia` | `motor-resistencia` | ? | ? | sí | ? | 65 / 12 | sí | POST /resistencia/axial, POST /resistencia/torsion, POST /resistencia/flexion, POST /resistencia/esfuerzos, POST /resistencia/recipiente, POST /resistencia/material, POST /resistencia/combinada, POST /resistencia/pandeo, POST /resistencia/eje |
| `suelos` | `motor-suelos` | ? | ? | sí | ? | 56 / 6 | sí | POST /suelos/fases, POST /suelos/perfil, POST /suelos/permeametro, POST /suelos/filtracion, POST /suelos/red-flujo, POST /suelos/empuje-rankine, POST /suelos/empuje-coulomb, POST /suelos/consolidacion, POST /suelos/trayectoria, POST /suelos/envolvente |
| `topovia` | `motor-topovia` | ? | ? | sí | ? | 64 / 11 | sí | POST /topovia/poligonal-cerrada, POST /topovia/volumenes, POST /topovia/curva-circular |
| `vias` | `motor-vias` | ? | ? | no | ? | 125 / 4 | sí | POST /vias/geometrico, POST /vias/pavimentos, POST /vias/mantenimiento, POST /vias/topografia/cierre, POST /vias/ntc/2017, POST /vias/ntc/4342, POST /vias/ntc/121, POST /vias/ntc/1299, POST /vias/ntc/1362, POST /vias/ntc/3459, POST /vias/ntc/3493, POST /vias/ntc/3502, POST /vias/ntc/3760, POST /vias/ntc/4018, POST /vias/ntc/4024, POST /vias/ntc/4924/agregado, POST /vias/ntc/4924/mamposteria, POST /vias/ntc/5147, POST /vias/ntc/6008 |
| `viento` | `motor-viento` | ? | ? | sí | ? | 39 / 5 | sí | POST /viento/presiones-componentes |
| `vulnerabilidad_vivienda` | `motor-vulnerabilidad-vivienda` | ? | ? | no | ? | 21 / 0 | sí | GET /vulnerabilidad-vivienda/checklist, POST /vulnerabilidad-vivienda/evaluar |

El conteo de pruebas son funciones `test_*`; una prueba parametrizada cuenta una vez.

## Evidencia atestada

### `aquai`
- condicion 4: Pendiente de re-verificar en AWS Lambda (#664): la llamada real anterior fue contra una revisión de Cloud Run que ya no sirve tráfico.
- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en POST /aquai/verificar/res0330, GET /aquai/hidrologia/estaciones-ideam, GET /aquai/hidrologia/precipitacion-ideam, GET /aquai/hidrologia/caudal-ideam

### `cargas`
- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en GET /cargas/tablas

### `geopot`
- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en POST /geopot/sismica, GET /geopot/sismica/resumen, POST /geopot/laboratorio/suelos/corte-directo, POST /geopot/laboratorio/suelos/consolidacion, POST /geopot/laboratorio/agregados/grueso, POST /geopot/laboratorio/agregados/fino

### `geotecnia`
- condicion 1: docs/REGLAS_MOTORES_DE_CALCULO.md declara que motor-geotecnia cumple 1–3 en su primer corte. Atestación heredada de ese documento; no re-verificada en esta revisión.
- condicion 2: Mismo documento (cumple 1–3). Atestación heredada; no re-verificada en esta revisión.
- condicion 4: Pendiente de re-verificar en AWS Lambda (#664): la llamada real anterior fue contra una revisión de Cloud Run que ya no sirve tráfico.

### `gerencia`
- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en GET /gerencia/glosario, POST /gerencia/evm/snapshot, POST /gerencia/evm/portafolio, POST /gerencia/ml/riesgo, GET /gerencia/programacion/festivos/{anio}

### `licuacion`
- condicion 4: Pendiente de re-verificar en AWS Lambda (#664): la llamada real anterior fue contra una revisión de Cloud Run que ya no sirve tráfico. Además, la licuación usa por defecto el método v2 (Boulanger e Idriss 2014) desde el 2026-12-07 (#600): la llamada de 2026-11-16 fue con v1.

### `numerico`
- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en GET /numerico/familias

### `redes`
- condicion 1: docs/VALIDACION_REDES_EPANET_2026-11.md y packages/motor-redes/tests/test_validacion_epanet.py: Hardy-Cross, soluciones cerradas, scipy y casos EPANET (Net1, todinitest); golpe de ariete contra Joukowsky y onda cuadrada. Es validación frente a otro solver y a casos analíticos, no contra datos medidos.
- condicion 2: Dos revisiones adversarias (solver permanente; bombas, válvulas y periodo extendido) corregidas en el commit 3160c9a; pruebas en packages/motor-redes/tests/test_revision2.py.
- condicion 4: Pendiente de re-verificar en AWS Lambda (#664): la llamada real anterior fue contra una revisión de Cloud Run que ya no sirve tráfico.

### `vias`
- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en POST /vias/geometrico, POST /vias/pavimentos, POST /vias/mantenimiento, POST /vias/topografia/cierre, POST /vias/ntc/2017, POST /vias/ntc/4342, POST /vias/ntc/121, POST /vias/ntc/1299, POST /vias/ntc/1362, POST /vias/ntc/3459, POST /vias/ntc/3493, POST /vias/ntc/3502, POST /vias/ntc/3760, POST /vias/ntc/4018, POST /vias/ntc/4024, POST /vias/ntc/4924/agregado, POST /vias/ntc/4924/mamposteria, POST /vias/ntc/5147, POST /vias/ntc/6008

### `vulnerabilidad_vivienda`
- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en GET /vulnerabilidad-vivienda/checklist
