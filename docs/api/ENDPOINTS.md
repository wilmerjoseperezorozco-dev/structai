# Contrato de la API de StructAI

> Archivo **generado** por `scripts/inventario/contrato_api.py` desde `main.app.openapi()`. No lo edites a mano:
> cambia el router y regenera. El CI falla si este archivo y el código no coinciden.

API: **StructAI API v1.17.0**. El contrato completo, legible por máquina, está en
[`openapi.json`](openapi.json). Cada ruta existe además con el prefijo `/v1` (mismo comportamiento).

## Resumen

| Indicador | Valor |
|---|---:|
| Endpoints (sin contar la copia en `/v1`) | 245 |
| Con esquema de salida declarado | 212 |
| Sin esquema de salida (devuelven un `dict` libre) | 33 |
| Máximo permitido sin esquema (trinquete, solo baja) | 33 |
| Con esquema, pero con `ResultadoMotor.valor` libre (`Any`) | 7 |
| Máximo permitido con valor libre (trinquete, solo baja) | 7 |

Un endpoint sin esquema de salida obliga a leer el código para saber qué devuelve, y un cambio en el motor puede
romper la web sin que ninguna prueba avise. Tiparlos es la meta de F1 (#356). La meta final es que ninguno
tenga el `valor` libre: cada resultado declara sus campos (marcados abajo con «valor libre»).

## Por grupo

| Grupo | Endpoints | Con salida tipada |
|---|---:|---:|
| APU | 7 | 5 |
| Acero formado en frío | 9 | 9 |
| Admin | 2 | 0 |
| Análisis estructural | 10 | 9 |
| AquAI | 20 | 20 |
| Cargas | 3 | 3 |
| Concreto y excavación | 24 | 21 |
| Debug | 1 | 0 |
| Deformación | 1 | 1 |
| Detección | 1 | 1 |
| Dinámica | 7 | 7 |
| Diseño integral | 7 | 4 |
| Edificaciones existentes | 1 | 1 |
| Escombros | 2 | 2 |
| Estática | 7 | 7 |
| Exploración geotécnica | 2 | 2 |
| Fluidos | 19 | 19 |
| GeoPot | 20 | 17 |
| Geometría | 4 | 4 |
| Geotecnia | 8 | 8 |
| Gerencia | 17 | 17 |
| Licuación | 2 | 0 |
| Modelos numéricos | 2 | 2 |
| Normativa | 3 | 2 |
| Noticias | 1 | 0 |
| Pagos | 2 | 2 |
| Pilotes | 3 | 0 |
| Priorización de vivienda | 2 | 2 |
| Protección contra incendios | 1 | 1 |
| Proyecto (DAG) | 2 | 0 |
| Redes hidráulicas | 4 | 0 |
| Resistencia de materiales | 9 | 9 |
| Sistema | 2 | 0 |
| Suelos | 10 | 10 |
| TopoVía | 4 | 4 |
| Viento | 2 | 2 |
| Voz | 1 | 1 |
| Vulnerabilidad Vivienda | 3 | 0 |
| Vías | 20 | 20 |

## APU

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/apu/calculate` | — | APUDesglose | Apu Calculate |
| POST | `/apu/calculate-batch` | — | — | Apu Calculate Batch |
| POST | `/apu/calculate-dinamico` | APUCantidadesRequest | APUDesglose | Apu Calculate Dinamico |
| GET | `/apu/list` | — | APUItem[] | Apu List |
| POST | `/apu/losa-aligerada` | APULosaAligeradaRequest | APULosaAligerada | Apu Losa Aligerada |
| POST | `/apu/parejas-criticas` | SolicitudParejasCriticas | ResultadoParejasCriticas | Geometría frente a cobro: formaleta, excavación, acero, concreto, mano de obra y materiales compuestos |
| GET | `/apu/plantilla` | — | — | Apu Plantilla |

## Acero formado en frío

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/acero-frio/perfil-c/arrugamiento` | SolicitudArrugamiento | ResultadoArrugamiento | Arrugamiento del alma (F.4.3.3-56) e interacción con flexión |
| POST | `/acero-frio/perfil-c/compresion` | SolicitudCompresion | ResultadoCompresion | φcPn: pandeo global, local y distorsional |
| POST | `/acero-frio/perfil-c/flexion` | SolicitudFlexion | ResultadoFlexion | φbMn: sección, pandeo lateral-torsional y distorsional |
| POST | `/acero-frio/perfil-c/flexocompresion` | SolicitudFlexocompresion | ResultadoFlexocompresion | Carga axial a compresión y momento (F.4.3.5.2) |
| POST | `/acero-frio/perfil-c/flexotension` | SolicitudFlexotension | ResultadoFlexotension | Carga axial a tensión y momento (F.4.3.5.1) |
| POST | `/acero-frio/perfil-c/propiedades` | PerfilC | ResultadoPropiedades | Propiedades brutas y sectoriales de una C |
| POST | `/acero-frio/perfil-c/tension` | SolicitudTension | ResultadoTension | φTn: fluencia y rotura en la sección neta |
| POST | `/acero-frio/perfil-c/viga` | SolicitudViga | ResultadoViga | Flexión, cortante e interacción (F.4.3.3-54) |
| GET | `/acero-frio/salud` | — | SaludAceroFrio | Salud |

## Admin

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/admin/feedback` | — | — | Admin Feedback |
| GET | `/admin/usuarios` | — | — | Admin Listar Usuarios |

## Análisis estructural

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/analisis/cargas-tributarias` | SolicitudTributariasApi | ResultadoTributarias | Cargas de piso (declaradas o del avalúo de motor-cargas) trasladadas a las vigas del pórtico por áreas aferentes, con traza y combinaciones gravitacionales verificadas por equilibrio |
| POST | `/analisis/cross` | SolicitudCross | ResultadoCross | Distribución de momentos de Cross y pendiente-deflexión en pórticos sin ladeo, verificados contra la rigidez directa |
| POST | `/analisis/edificio-3d/espectral` | SolicitudEspectral3D | RespuestaEspectral3D | Edificio 3D por análisis dinámico elástico espectral (A.5.4): modos, ajuste A.5.4.5 y derivas |
| POST | `/analisis/edificio-3d/fhe` | SolicitudEdificio3D | ResultadoFHE3D | Edificio 3D por fuerza horizontal equivalente: torsión accidental, irregularidad torsional y derivas |
| POST | `/analisis/lineas-influencia` | SolicitudInfluencia | ResultadoInfluencia | Líneas de influencia de reacciones, cortante y momento en vigas continuas, con carga móvil declarada; verificadas por Müller-Breslau o equilibrio |
| POST | `/analisis/metodo-fuerzas` | SolicitudMetodoFuerzas | ResultadoMetodoFuerzas | Método de las fuerzas (flexibilidad) con las redundantes declaradas, verificado contra la rigidez directa |
| POST | `/analisis/portico` | SolicitudPortico | ResultadoPortico | Pórtico plano por rigidez directa, con verificación de equilibrio global (ΣF = 0, ΣM = 0) |
| POST | `/analisis/r-piso` | SolicitudRPiso | VerificacionRPiso | Indicador R_piso: ¿el diafragma rígido equivocará en 5 % o más? (CANDIDATA, tamizaje) |
| GET | `/analisis/salud` | — | — | Salud |
| POST | `/analisis/trabajo-virtual` | SolicitudTrabajoVirtual | ResultadoTrabajoVirtual | Desplazamiento o giro de un nudo por trabajo virtual (carga unitaria), con temperatura y errores de fabricación; verificado contra la rigidez directa y Castigliano |

## AquAI

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/aquai/caudales` | CaudalesRequest | CaudalesResponse | Dotación y caudales de diseño (Qmd, Qmh, Qci) |
| POST | `/aquai/hidraulica` | HazenWilliamsRequest | HazenWilliamsResponse | Hidráulica de tuberías — Hazen-Williams |
| POST | `/aquai/hidraulica/ariete` | ArieteRequest | ArieteResponse | Golpe de ariete (Joukowski) |
| POST | `/aquai/hidraulica/bombeo` | BombeoRequest | BombeoResponse | Estación de bombeo — TDH, potencia y NPSH |
| POST | `/aquai/hidraulica/manning` | ManningRequest | ManningResponse | Manning — alcantarillado a gravedad |
| POST | `/aquai/hidrologia` | HidrologiaRequest | HidrologiaResponse | Hidrología — caudal de diseño (Método Racional) |
| GET | `/aquai/hidrologia/caudal-ideam` | — | CaudalIdeamResponse | Caudal medio mensual reciente de ríos IDEAM (contexto de riesgo de inundación) |
| POST | `/aquai/hidrologia/caudal-minimo` | SolicitudCaudalMinimo | CaudalMinimo | Caudal mínimo Q95 de TAMIZAJE en ríos permanentes sin aforo (CANDIDATA, #1568) |
| POST | `/aquai/hidrologia/caudal-regional` | SolicitudCaudalRegional | CaudalRegional | Caudal máximo de TAMIZAJE en sitios sin aforo (área y lluvia de la cuenca, #1562) |
| GET | `/aquai/hidrologia/estaciones-ideam` | — | EstacionesIdeamResponse | Estaciones IDEAM cercanas al proyecto (dato real de referencia) |
| GET | `/aquai/hidrologia/precipitacion-ideam` | — | PrecipitacionIdeamResponse | Observaciones recientes de precipitación IDEAM (dato real, sin validar) |
| POST | `/aquai/poblacion` | PoblacionRequest | PoblacionResponse | Proyección de población de diseño |
| POST | `/aquai/reporte/memoria` | SolicitudMemoria | archivo application/pdf | Generar memoria de cálculo en PDF |
| GET | `/aquai/salud` | — | SaludAquAI | Salud |
| POST | `/aquai/saneamiento/lagunas` | SolicitudLagunas | ResultadoLagunas | Sistema lagunar en serie: anaerobia, facultativa y maduración óptimas (Res. 0330) |
| POST | `/aquai/saneamiento/ptap` | PTAPRequest | ResultadoPTAP | Dimensionar PTAP (contrato ResultadoMotor; detalle en `valor`) |
| POST | `/aquai/saneamiento/ptar` | PTARRequest | ResultadoPTAR | Dimensionar PTAR (contrato ResultadoMotor; detalle en `valor`) |
| POST | `/aquai/sui/reporte` | ReporteSUIRequest | ReporteSUIResponse | Estructura de reporte para el portal SUI |
| POST | `/aquai/tarifas/calcular` | TarifaRequest | TarifaResponse | Tarifas CRA por estrato |
| POST | `/aquai/verificar/res0330` | VerificacionRes0330Request | VerificacionRes0330Response | Verificar requisitos de la Res. 0330/2017 (cámaras de caída, SUDS) con vigencia |

## Cargas

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/cargas/avaluo` | SolicitudAvaluo | ResultadoAvaluo | Avalúo de carga muerta y viva por m² de entrepiso o cubierta |
| GET | `/cargas/salud` | — | SaludCargas | Salud |
| GET | `/cargas/tablas` | — | CatalogoCargas | Claves y valores de las tablas de cargas |

## Concreto y excavación

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/concreto/columna` | SolicitudColumnaConcreto | ResultadoColumnaConcreto | Diseño de una columna a flexo-compresión uniaxial (NSR-10 C.10, C.21) |
| POST | `/concreto/columna-biaxial` | SolicitudColumnaBiaxial | ResultadoColumnaBiaxial | Columna rectangular a flexo-compresión biaxial por compatibilidad de deformaciones (NSR-10 C.10.2, C.10.3) |
| POST | `/concreto/despiece` | SolicitudDespiece | ResultadoDespiece | Despiece del acero del proyecto: traslapos C.12.15 y compra de mínima longitud (ILP) por diámetro |
| POST | `/concreto/embebidos` | SolicitudEmbebidos | ResultadoEmbebidos | ¿Cabe la tubería en la losa, viga, muro o columna? Hidráulica, sanitaria y eléctrica (NSR-10 C.6.3 y C.8.13.7) |
| POST | `/concreto/excavacion-vecinos` | SolicitudVecinos | ResultadoVecinos | Asentamiento del vecino de una excavación: envolvente empírica, tamizado y distorsión (NSR-10 H.5.1.3.2) |
| POST | `/concreto/figuras-acero` | SolicitudFiguras | ResultadoFiguras | Longitudes normativas de una barra (ld, traslapos, ldh, ganchos, doblado) y verificación del detalle |
| POST | `/concreto/losa-abertura` | SolicitudAberturaRapida | ResultadoAberturaRapida | ¿Se puede abrir este hueco en la losa sin un análisis especial? Regla rápida (NSR-10 C.13.4.2) |
| POST | `/concreto/losa-clasificacion` | SolicitudClasificacionLosa | ResultadoClasificacionLosa | ¿La losa trabaja en una o en dos direcciones? Regla que manda, áreas aferentes y con qué cálculo seguir (NSR-10 C.13.1.6) |
| POST | `/concreto/losa-colaborante` | SolicitudLosaColaborante | ResultadoLosaColaborante | Losa con lámina colaborante (metaldeck): vaciado, sección compuesta, pernos y flecha (NSR-10 F.4.7) |
| POST | `/concreto/losa-dos-direcciones` | SolicitudLosaDosDirecciones | ResultadoLosaDosDirecciones | Placa plana maciza en dos direcciones: diseño directo por franjas y punzonamiento (NSR-10 C.13.6, C.11.11) |
| POST | `/concreto/losa-flecha` | SolicitudFlechaLosa | ResultadoFlechaLosa | Flecha inmediata y a largo plazo de una losa en una dirección, maciza o nervada (NSR-10 C.9.5.2) |
| POST | `/concreto/losa-nervada` | SolicitudLosaNervada | ResultadoLosaNervada | Losa aligerada en una dirección: geometría C.8.13, nervio, loseta, cortante y riostras |
| POST | `/concreto/losa-placa` | SolicitudLosaPlaca | ResultadoLosaPlaca | Losa maciza con aberturas, sobre vigas, muros o columnas, por elementos finitos (NSR-10 C.13.4.1 y C.11.11.6) |
| POST | `/concreto/losa-sobre-vigas` | SolicitudLosaSobreVigas | ResultadoLosaSobreVigas | Losa maciza o reticular (waffle) en dos direcciones sobre vigas rígidas o muros (NSR-10 C.13.9) |
| POST | `/concreto/losa-una-direccion` | SolicitudLosaUnaDireccion | ResultadoLosaUnaDireccion | Losa maciza en una dirección: espesor, momentos por coeficientes, refuerzo y cortante (NSR-10 C.9.5, C.13.5.5.3) |
| POST | `/concreto/muro-contencion` | SolicitudMuro | ResultadoMuro | Muro de contención en voladizo: dimensiones, estabilidad, sismo y refuerzo (NSR-10 H.6 y Título C) |
| POST | `/concreto/pantalla-multinivel` | SolicitudPantallaMultinivel | ResultadoPantallaMultinivel | Pantalla con varios apoyos: envolvente aparente, cargas en puntales o anclajes, etapas y anclaje (NSR-10 H.5.1.2) |
| POST | `/concreto/pedestal` | SolicitudPedestal | ResultadoPedestal | Pedestal cuadrado bajo columna: refuerzo mínimo que cumple compresión, aplastamiento, esbeltez y cortante por fricción |
| GET | `/concreto/salud` | — | — | Salud |
| POST | `/concreto/tablestaca` | SolicitudTablestaca | ResultadoTablestaca | Tablestaca o pantalla en voladizo o con un apoyo, con estratos, freático, sifonamiento y falla de fondo (NSR-10 H.5) |
| POST | `/concreto/talud` | SolicitudTalud | — | Estabilidad de talud de excavación por Bishop (NSR-10 H.2.4) |
| POST | `/concreto/transporte-acero` | SolicitudTransporte | ResultadoTransporte | ¿Cabe el despiece en el vehículo? Corte en tienda, empalmes con traslapo clase B, viajes, combustible y CO₂ |
| POST | `/concreto/viga` | SolicitudVigaConcreto | ResultadoVigaConcreto | Diseño de una viga de pórtico desde sus demandas (NSR-10 C.10, C.11, C.21) |
| POST | `/concreto/zapata` | SolicitudZapata | — | Diseño de zapata aislada (NSR-10 C.11, C.15, H.4) |

## Debug

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/ask/route` | — | — | Debug Route |

## Deformación

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/deform` | DeformRequest | DeformResponse · valor libre | Deform Analyze |

## Detección

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/detect` | — | DetectResponse | Detect Structural |

## Dinámica

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/dinamica/armonica` | SolicitudArmonica | ResultadoArmonica | Respuesta estacionaria a carga armónica o desbalance rotatorio: Rd, fase y transmisibilidad |
| POST | `/dinamica/carga-general` | SolicitudCargaGeneral | ResultadoCargaGeneral | Respuesta a impulso, escalón, rampa, pulso rectangular o carga tabulada (Duhamel exacta) |
| POST | `/dinamica/edificio-cortante` | SolicitudEdificioCortante | ResultadoEdificioCortante | Edificio de cortante de varios GDL: modos, masas efectivas, respuesta espectral NSR-10 (SRSS y CQC) y superposición modal en el tiempo |
| POST | `/dinamica/elastoplastico` | SolicitudElastoplastico | ResultadoElastoplastico | 1 GDL elastoplástico bilineal ante un acelerograma: ductilidad demandada, R–μ–T y balance de energía |
| POST | `/dinamica/espectro` | SolicitudEspectro | ResultadoEspectro | Espectro de respuesta (Sd, PSv, PSa) desde un acelerograma declarado, comparado con NSR-10 A.2.6 |
| POST | `/dinamica/integracion` | SolicitudIntegracion | ResultadoIntegracion | Integración paso a paso de 1 GDL: Newmark (aceleración promedio o lineal) o diferencia central, con criterio de estabilidad |
| POST | `/dinamica/vibracion-libre` | SolicitudVibracionLibre | ResultadoVibracionLibre | Vibración libre de 1 GDL (sin, sub, crítico y sobreamortiguado), decremento logarítmico |

## Diseño integral

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/orquestador/edificio-3d/cimentacion` | SolicitudCimentacionEdificio3D | ResultadoCimentacion3D | Cimentación del edificio 3D: MEDICIÓN de zapatas (no es diseño; no sustituye el diseño geotécnico ni estructural) |
| POST | `/orquestador/edificio-3d/diseno` | SolicitudDisenoEdificio3D | ResultadoDisenoEdificio3D | Edificio de pórticos 3D: sismo, deriva, viento opcional y refuerzo de vigas, columnas y nudos |
| POST | `/orquestador/portico-integral` | SolicitudDisenoIntegral | — | Diseño integral de pórtico: mínimo costo sobre una rejilla acotada |
| POST | `/orquestador/portico-pareto` | SolicitudParetoPortico | — | Optimizador de pórtico: frontera de Pareto exacta (costo, acero, concreto, CO₂e, deriva, D/C) |
| POST | `/orquestador/portico-por-pisos` | SolicitudPorPisos | ResultadoPorPisos | Pórtico con secciones por piso (MILP + verificación exacta): solución factible acotada, no óptimo global |
| POST | `/orquestador/portico-punta-a-punta` | SolicitudPuntaAPunta | ResultadoPuntaAPunta | Pórtico de punta a punta: diseño por pisos, equilibrio del pórtico final, cartilla de hierros y despiece |
| GET | `/orquestador/salud` | — | — | Salud |

## Edificaciones existentes

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/existentes/evaluacion` | SolicitudEvaluacionExistente | ResultadoEvaluacionExistente | Índices de sobreesfuerzo y flexibilidad de una edificación existente (NSR-10 A.10.4 y A.10.9.2) |

## Escombros

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/escombros/estrategia` | EscombrosRequest | EscombrosResponse | Costo convencional contra mina urbana del escombro de un conjunto de edificaciones |
| GET | `/escombros/salud` | — | SaludEscombros | Salud |

## Estática

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/estatica/armadura` | SolicitudArmadura | ResultadoArmadura | Fuerzas en las barras y reacciones de una armadura plana por el método de los nudos |
| POST | `/estatica/armadura-espacial` | SolicitudArmadura3D | ResultadoArmadura3D | Armadura espacial por el método de los nudos: determinación 3j, reacciones, fuerzas y barras nulas |
| POST | `/estatica/cable` | CableConcentradas \| CableParabolico \| CableCatenaria | ResultadoCable | Cables con cargas concentradas, carga uniforme horizontal (parábola) o peso propio (catenaria): tensión horizontal, tensiones máximas, geometría y longitud |
| POST | `/estatica/cuerpo-3d` | SolicitudCuerpo3D | ResultadoCuerpo3D | Reacciones y determinación de un cuerpo rígido en el espacio (6 ecuaciones de equilibrio) |
| POST | `/estatica/cuerpos-rigidos` | SolicitudCuerpos | ResultadoCuerpos | Reacciones, determinación (isostática, hiperestática, inestable) y diagramas N/V/M de cuerpos rígidos planos unidos por rótulas |
| POST | `/estatica/friccion` | FriccionBloque \| FriccionBanda \| FriccionCuna | ResultadoFriccion | Fricción seca: bloque que desliza o vuelca sobre un plano, y banda sobre tambor |
| POST | `/estatica/seccion` | SolicitudSeccion | ResultadoSeccion | Centroide, inercias centroidales, ejes principales, radios de giro y módulos de una sección compuesta |

## Exploración geotécnica

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/exploracion/pre-diseno` | SolicitudExploracion | Dict[str, ResultadoMotor] · valor libre | Pre-diseño del estudio geotécnico: categoría, sondeos y profundidad (NSR-10 H.3) |
| GET | `/exploracion/salud` | — | SaludMotor | Salud |

## Fluidos

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/fluidos/aceleracion` | SolicitudAceleracion | ResultadoAceleracionMotor | Superficie libre y presión en un tanque con aceleración lineal o rotación, conservando el volumen |
| POST | `/fluidos/agua` | SolicitudAgua | ResultadoAguaMotor | Densidad, viscosidad, tensión superficial y presión de vapor del agua por temperatura (IAPWS) |
| POST | `/fluidos/buckingham` | SolicitudBuckingham | ResultadoBuckinghamMotor | Grupos adimensionales por el teorema π, verificados con un cambio de unidades |
| POST | `/fluidos/chorro` | SolicitudChorro | ResultadoChorroMotor | Fuerza y potencia de un chorro libre sobre una placa o un álabe, fijos o móviles, verificadas por energía |
| POST | `/fluidos/codo` | SolicitudCodo | ResultadoCodoMotor | Fuerza de anclaje de un codo o reducción por cantidad de movimiento 2D, verificada en ejes girados |
| POST | `/fluidos/compuerta` | FuerzaHidrostatica | ResultadoCompuertaMotor | Fuerza hidrostática y centro de presión sobre una compuerta rectangular vertical |
| POST | `/fluidos/compuerta-fondo` | SolicitudCompuertaFondo | ResultadoCompuertaFondoMotor | Caudal y fuerza en una compuerta de fondo con descarga libre, con chequeo de ahogamiento |
| POST | `/fluidos/energia` | SolicitudEnergia | ResultadoEnergiaMotor | Presión aguas abajo por la ecuación de energía con pérdida declarada y continuidad |
| POST | `/fluidos/flotacion` | SolicitudFlotacion | ResultadoFlotacionMotor | Calado, metacentro y estabilidad inicial de un cajón flotante, verificados con el brazo adrizante exacto |
| POST | `/fluidos/manometro` | SolicitudManometro | ResultadoManometroMotor | Presión al final de un manómetro de varios fluidos, verificada por el recorrido inverso |
| POST | `/fluidos/medidor-presion` | SolicitudMedidorPresion | ResultadoMedidorPresionMotor | Caudal de un Venturi, boquilla o placa de orificio con el coeficiente declarado, verificado por energía |
| POST | `/fluidos/momento` | SolicitudMomento | ResultadoMomentoMotor | Fuerza de la pared sobre el fluido por cantidad de movimiento 1D |
| POST | `/fluidos/orificio` | SolicitudOrificio | ResultadoOrificioMotor | Caudal por un orificio de pared libre o sumergido, comparado con la integral de la velocidad |
| POST | `/fluidos/plano-inclinado` | SolicitudPlanoInclinado | ResultadoPlanoInclinadoMotor | Fuerza y centro de presión sobre una placa inclinada (rectángulo, círculo o triángulo), verificados por integración |
| POST | `/fluidos/presion` | EstadoHidrostatico | ResultadoPresionMotor | Presión absoluta y manométrica a una profundidad en un líquido en reposo |
| POST | `/fluidos/similitud` | SolicitudSimilitud | ResultadoSimilitudMotor | Escalas modelo–prototipo por Froude o Reynolds, con los dos números en ambos |
| POST | `/fluidos/superficie-curva` | SolicitudSuperficieCurva | ResultadoSuperficieCurvaMotor | Fuerza sobre una compuerta de arco circular, con proyecciones verificadas por integración de la presión |
| POST | `/fluidos/tuberia` | SolicitudTuberia | ResultadoTuberiaMotor | Pérdida, caudal o diámetro de una tubería por Darcy-Weisbach (laminar o Colebrook) con pérdidas menores, comparado con Hazen-Williams |
| POST | `/fluidos/vertedero` | SolicitudVertedero | ResultadoVertederoMotor | Caudal de un vertedero rectangular, triangular o Cipolletti, verificado por integración |

## GeoPot

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/amenaza-sismica` | — | — | Amenaza Sismica Municipio |
| POST | `/geopot/espectro` | EspectroRequest | EspectroResponse | Espectro elástico de diseño NSR-10 A.2.6 por municipio, perfil de suelo y grupo de uso |
| POST | `/geopot/laboratorio/agregados/fino` | AgregadoFinoRequest | AgregadoFinoResponse | Verificación de agregado fino / arena (NTC 174/237/77) |
| POST | `/geopot/laboratorio/agregados/grueso` | AgregadoGruesoRequest | AgregadoGruesoResponse | Verificación de agregado grueso (NTC 174/237/218) |
| POST | `/geopot/laboratorio/concreto` | ConcretoRequest | ConcretoResponse | Informe completo de ensayo de concreto (NTC 673/396, conformidad ACI 318/NSR-10) |
| POST | `/geopot/laboratorio/mezcla` | MezclaACIRequest | MezclaACIResponse | Diseño de mezcla de concreto (ACI 211.1, referencial) |
| POST | `/geopot/laboratorio/suelos/aashto` | AASHTORequest | AASHTOResponse | Clasificación AASHTO M145 |
| POST | `/geopot/laboratorio/suelos/cbr` | CBRRequest | CBRResponse | CBR de laboratorio (INV E-148) + espesor referencial de pavimento |
| POST | `/geopot/laboratorio/suelos/consolidacion` | motor_geopot__consolidacion__SolicitudConsolidacion | motor_geopot__schemas_salida__ResultadoConsolidacion | Consolidación unidimensional: Cc, Cr, σ'p (Casagrande y Pacheco Silva), OCR y Cv (Taylor y Casagrande) (INV E-151) |
| POST | `/geopot/laboratorio/suelos/corte-directo` | SolicitudCorteDirecto | ResultadoCorteDirecto | Corte directo: envolvente de Mohr-Coulomb, c y φ de pico y residual (INV E-154) |
| POST | `/geopot/laboratorio/suelos/granulometria` | GranulometriaRequest | GranulometriaResponse | Granulometría por tamizado (INV E-123 / NTC 77) |
| POST | `/geopot/laboratorio/suelos/proctor` | ProctorRequest | ProctorResponse | Compactación Proctor (INV E-141/142) |
| POST | `/geopot/laboratorio/suelos/triaxial` | SolicitudTriaxial | ResultadoTriaxial | Triaxial UU/CU/CD: círculos de Mohr, su, c y φ en totales y efectivos (INV E-153) |
| POST | `/geopot/laboratorio/suelos/uscs` | USCSRequest | USCSGrueso \| USCSFino | Clasificación USCS (ASTM D2487) |
| GET | `/geopot/salud` | — | SaludGeoPot | Salud |
| POST | `/geopot/sismica` | ZonaSismicaRequest | SismicaMunicipio \| SismicaDepartamento · valor libre | Zona sísmica NSR-10 por municipio (Apéndice A-4) |
| GET | `/geopot/sismica/resumen` | — | ResumenZonasResponse | Resumen nacional de zonas sísmicas |
| POST | `/geopot/tierras/estados-volumetricos` | SolicitudEstadosVolumetricos | ResultadoEstadosVolumetricos | Volumen en banco, suelto y compactado por masa seca, sin factores típicos (#1460) |
| GET | `/sitio` | — | — | Sitio Por Municipio |
| POST | `/sitio` | SitioRequest | — | Sitio Por Coordenada |

## Geometría

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/geometria/angulo` | SolicitudAngulo | ResultadoAngulo | Convierte un ángulo entre grados decimales, grados-minutos-segundos, radianes, gon, azimut y rumbo |
| POST | `/geometria/componentes` | SolicitudComponentes | ResultadoComponentes | Componentes horizontal, vertical, normal y paralela de una fuerza o longitud sobre un plano inclinado |
| POST | `/geometria/semejanza` | SolicitudSemejanza | ResultadoSemejanza | Lados de un triángulo semejante a otro conocido, con la razón de lados y de áreas |
| POST | `/geometria/triangulo` | SolicitudTriangulo | ResultadoTriangulo | Resuelve un triángulo (LLL, LAL, ALA, AAL o LLA con 0, 1 o 2 soluciones) por dos métodos, con intervalo de medida |

## Geotecnia

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/geotecnia/asentamiento` | SolicitudAsentamiento | ResultadoAsentamiento | Asentamiento por consolidación primaria y tiempo (NSR-10 H.4.9) |
| POST | `/geotecnia/asentamiento-montecarlo` | SolicitudMonteCarlo | ResultadoMonteCarlo | Monte Carlo del asentamiento primario con Cc y e0 inciertos (NSR-10 H.4.9.2) |
| POST | `/geotecnia/asentamiento-total` | SolicitudAsentamientoTotal | ResultadoAsentamientoTotal | Asentamiento total a 20 años: inmediato + consolidación + secundario (NSR-10 H.4.8.4, H.4.9.2) |
| POST | `/geotecnia/diferencial` | SolicitudDiferencial | ResultadoDiferencial | Asentamiento diferencial y giro (NSR-10 Tabla H.4.9-1 y H.4.9.4) |
| POST | `/geotecnia/multicapa` | SolicitudMulticapa | ResultadoMulticapa | Consolidación unidimensional multicapa en el tiempo (NSR-10 H.4.8.2) |
| POST | `/geotecnia/portante` | SolicitudPortante | ResultadoPortante | Capacidad portante de cimentación superficial (Vesić) |
| POST | `/geotecnia/portante-excentrica` | SolicitudPortanteExcentrica | ResultadoPortanteExcentrica | Capacidad portante con excentricidad e inclinación (Vesić; NSR-10 H.4.10, Tabla H.4.7-1) |
| GET | `/geotecnia/salud` | — | SaludGeotecnia | Salud |

## Gerencia

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/gerencia/economia/alternativas` | SolicitudAlternativas | ResultadoAlternativasMotor | VPN, CAUE, TIR, TIR modificada, beneficio/costo y recuperación, con vidas distintas |
| POST | `/gerencia/economia/depreciacion` | SolicitudDepreciacion | ResultadoDepreciacionMotor | Depreciación en línea recta, saldo decreciente o unidades de producción |
| POST | `/gerencia/economia/sensibilidad` | SolicitudSensibilidad | ResultadoSensibilidadMotor | Sensibilidad del VPN y punto de equilibrio por variable |
| POST | `/gerencia/economia/tasas` | SolicitudTasas | ResultadoTasasMotor | Conversión de tasas (nominal, efectiva, anticipada) y factores de interés compuesto |
| POST | `/gerencia/evm/portafolio` | PortfolioRequest | PortafolioResponse | Trazabilidad cruzada multi-obra: rankings, agregados y alertas |
| POST | `/gerencia/evm/snapshot` | SnapshotKPIRequest | SnapshotKPIResponse · valor libre | KPIs EVM (CPI/SPI/QPI/PPI/SV/CV/TCPI/EAC) de un único período |
| GET | `/gerencia/glosario` | — | Dict[str, MetaKPI] | Metadatos de los KPIs EVM (fórmula, unidad, rangos) |
| POST | `/gerencia/ml/anomalias` | ProjectSeriesRequest | AnomaliasResponse | Detección de anomalías (z-score) en la serie de un KPI |
| POST | `/gerencia/ml/correlacion` | ProjectSeriesRequest | CorrelacionResponse | Matriz de correlación de Pearson entre CPI/SPI/QPI/PPI |
| POST | `/gerencia/ml/fecha-termino` | ProjectSeriesRequest | FechaTerminoResponse | Estimación de fecha de término revisada según SPI actual |
| POST | `/gerencia/ml/forecast` | ProjectSeriesRequest | ForecastResponse | Proyección de KPIs para los próximos N períodos (regresión lineal) |
| POST | `/gerencia/ml/riesgo` | ProjectSeriesRequest | RiesgoResponse | Score de riesgo compuesto 0-100 basado en tendencias de CPI/SPI/QPI/PPI |
| POST | `/gerencia/obra/flujo-caja` | SolicitudFlujoObra | ResultadoFlujoObraMotor | Flujo de caja de obra con anticipo, actas y retención, capital de trabajo, curva S y avance real |
| POST | `/gerencia/obra/recursos` | SolicitudRecursos | ResultadoRecursosMotor | Nivelación de recursos en las holguras o asignación con capacidad limitada |
| POST | `/gerencia/programacion/cpm` | SolicitudProgramacion | ResultadoProgramacion | Programación de obra: ruta crítica CPM/PDM (FC, CC, FF, CF con desfases), holguras y fechas con festivos de Colombia |
| GET | `/gerencia/programacion/festivos/{anio}` | — | FestivosColombia | Festivos de Colombia de un año (Ley 51 de 1983) |
| GET | `/gerencia/salud` | — | SaludGerencia | Salud |

## Licuación

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/licuacion/salud` | — | — | Salud |
| POST | `/licuacion/spt` | SolicitudLicuacionSPT | — | Licuación por SPT: CSR, CRR, FS por estrato y LPI |

## Modelos numéricos

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/numerico/caso` | SolicitudModeloNumerico | ResultadoModeloNumerico | Resuelve un caso con la familia elegida y mide su error contra una solución independiente |
| GET | `/numerico/familias` | — | CatalogoNumerico | Tabla de las siete familias: para qué sirve cada una, cuándo no usarla y qué tiene ya StructAI |

## Normativa

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/ask` | AskRequest | AskResponse | Ask Norma |
| POST | `/consultar` | ConsultarRequest | ConsultarResponse | Consultar Delegado |
| POST | `/consultas/{consulta_id}/feedback` | FeedbackRequest | — | Registrar Feedback |

## Noticias

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/noticias` | — | — | Noticias |

## Pagos

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/pagos/checkout` | SolicitudPago | CobroFirmado | Crea el cobro del plan Pro y devuelve la página de pago |
| POST | `/pagos/wompi/eventos` | — | AvisoRecibido | Recibe el aviso firmado de Wompi |

## Pilotes

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/pilotes/asentamiento` | SolicitudAsentamientoPilotes | — | Asentamiento de un grupo de pilotes por zapata equivalente (NSR-10 H.4.4.2, H.4.9.2) |
| POST | `/pilotes/capacidad` | SolicitudPilotes | — | Capacidad axial a compresión de un grupo de pilotes (NSR-10 H.4.4.1, H.4.7) |
| GET | `/pilotes/salud` | — | — | Salud |

## Priorización de vivienda

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/priorizacion/salud` | — | SaludPriorizacion | Salud |
| POST | `/priorizacion/vivienda` | PriorizacionRequest | PriorizacionResponse | Qué viviendas intervenir primero y con qué intervención, dado un presupuesto |

## Protección contra incendios

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/incendios/hidraulica` | SolicitudHidraulicaApi | ResultadoHidraulica | Hidráulica de una red de rociadores en árbol (solo hidráulica: sin resistencia al fuego ni Títulos J/K) |

## Proyecto (DAG)

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/proyecto/estructural` | SolicitudProyectoEstructural | — | Diseño integral → análisis → zapata con artefactos versionados |
| GET | `/proyecto/salud` | — | — | Salud |

## Redes hidráulicas

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/redes/ariete` | SolicitudAriete | — | Golpe de ariete por el método de las características (tubería simple, cierre de válvula) |
| POST | `/redes/periodo` | SolicitudPeriodo | — | Periodo extendido con tanques de nivel variable y patrón de demanda |
| POST | `/redes/permanente` | SolicitudRed | — | Red mallada en estado permanente: cargas, caudales, presiones y velocidades |
| GET | `/redes/salud` | — | — | Salud |

## Resistencia de materiales

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/resistencia/axial` | SolicitudAxial | ResultadoAxial | Barras escalonadas con carga axial y temperatura, empotradas en uno o dos extremos (compatibilidad y holgura) |
| POST | `/resistencia/combinada` | SolicitudCombinada | ResultadoCombinada | Carga combinada en un punto (axial, flexión biaxial, torsión y cortante): estado de esfuerzo y criterio de falla |
| POST | `/resistencia/eje` | SolicitudEje | ResultadoEje | Ejes circulares en torsión por tramos, empotrados en uno o dos extremos (hiperestáticos por compatibilidad) |
| POST | `/resistencia/esfuerzos` | SolicitudEsfuerzos | ResultadoEsfuerzos | Transformación de esfuerzos, círculo de Mohr, principales 3D y criterios de falla según el tipo de material |
| POST | `/resistencia/flexion` | SolicitudFlexionSeccion | ResultadoFlexionSeccion | Esfuerzos por flexión biaxial y axial, cortante VQ/Ib y flujo de cortante en secciones de rectángulos, con sección transformada |
| POST | `/resistencia/material` | SolicitudMaterial | ResultadoMaterial | Propiedades de una curva σ–ε de ensayo: E, fluencia al 0,2 %, fu, ductilidad, resiliencia y tenacidad |
| POST | `/resistencia/pandeo` | SolicitudPandeo | ResultadoPandeo | Pandeo de columnas: K por apoyos, esbeltez, Euler o Johnson, factor de seguridad y viga-columna |
| POST | `/resistencia/recipiente` | SolicitudRecipiente | ResultadoRecipiente | Esfuerzos en recipientes cilíndricos y esféricos de pared delgada a presión interna |
| POST | `/resistencia/torsion` | SolicitudTorsion | ResultadoTorsion | Torsión de ejes circulares macizos o huecos y de secciones de pared delgada cerradas (Bredt) o abiertas |

## Sistema

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/data-status` | — | — | Data Status |
| GET | `/health` | — | — | Health |

## Suelos

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/suelos/consolidacion` | motor_suelos__consolidacion__SolicitudConsolidacion | ResultadoConsolidacionMotor | Asentamiento por consolidación (e–log σ′), tiempo de Terzaghi verificado con Crank-Nicolson y secundaria |
| POST | `/suelos/empuje-coulomb` | SolicitudCoulomb | ResultadoCoulombMotor | Empuje de Coulomb o Mononobe-Okabe con trasdós y relleno inclinados, verificado con la cuña de prueba |
| POST | `/suelos/empuje-rankine` | SolicitudRankine | ResultadoRankineMotor | Empuje de Rankine activo, pasivo o en reposo por estratos, con agua, sobrecarga y grieta; verificado con Mohr-Coulomb |
| POST | `/suelos/envolvente` | SolicitudEnvolvente | ResultadoEnvolventeMotor | Envolvente de Mohr-Coulomb (c′, φ′) ajustada a varios ensayos de falla |
| POST | `/suelos/fases` | EntradaFases | ResultadoFasesMotor | Relaciones de fase (n, S, γd, γ, γsat, γ′) desde Gs, e y w, verificadas con el diagrama de fases |
| POST | `/suelos/filtracion` | SolicitudFiltracion | ResultadoFiltracionMotor | Flujo vertical en estratos: k equivalentes, pérdidas, u y σ′ con filtración, sifonamiento |
| POST | `/suelos/perfil` | SolicitudPerfil | ResultadoPerfilMotor | Perfil 1D de σv, u y σ′ en estratos con nivel freático, condición hidrostática |
| POST | `/suelos/permeametro` | SolicitudPermeametro | ResultadoPermeametroMotor | Permeabilidad por permeámetro de carga constante o variable, verificada por Darcy o integración RK4 |
| POST | `/suelos/red-flujo` | SolicitudRedFlujo | ResultadoRedFlujoMotor | Red de flujo 2D bajo tablestaca (Laplace): caudal, gradiente de salida, sifonamiento y levantamiento |
| POST | `/suelos/trayectoria` | SolicitudTrayectoria | ResultadoTrayectoriaMotor | Trayectoria de esfuerzos s′–t y p′–q de un triaxial drenado o no drenado (Skempton), con la falla en Mohr-Coulomb |

## TopoVía

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/topovia/curva-circular` | SolicitudCurva | SalidaCurva | Elementos y replanteo por deflexiones de una curva circular simple |
| POST | `/topovia/poligonal-cerrada` | SolicitudPoligonal | SalidaPoligonal | Cierre y compensación de una poligonal cerrada (Bowditch o Tránsito) |
| GET | `/topovia/salud` | — | SaludTopovia | Salud |
| POST | `/topovia/volumenes` | SolicitudVolumenes | SalidaVolumenes | Volúmenes de corte y relleno por áreas medias y diagrama de masas |

## Viento

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/viento/presiones-componentes` | SolicitudPresiones | Dict[str, ResultadoMotor] · valor libre | Presiones de viento en componentes y revestimientos de edificios bajos (NSR-10 B.6.5) |
| GET | `/viento/salud` | — | SaludViento | Salud |

## Voz

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/voz/transcribir` | — | Transcripcion | Convierte una nota de voz en texto |

## Vulnerabilidad Vivienda

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/vulnerabilidad-vivienda/checklist` | — | — | Los 15 criterios del checklist AIS, con sus 3 descripciones cada uno |
| POST | `/vulnerabilidad-vivienda/evaluar` | EvaluacionVulnerabilidadRequest | — | Calcula la vulnerabilidad sísmica ponderada a partir de las 15 respuestas del checklist |
| GET | `/vulnerabilidad-vivienda/salud` | — | — | Salud |

## Vías

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/vias/geometrico` | DisenoGeometricoRequest | DisenoGeometricoResponse · valor libre | Validación de diseño geométrico (Manual INVIAS 2008/2025) |
| POST | `/vias/mantenimiento` | MantenimientoRequest | MantenimientoResponse | Diagnóstico y planificación de mantenimiento (Manual INVIAS 2016) |
| POST | `/vias/ntc/121` | NTC121Request | NTC121Response | Cemento hidráulico — especificación de desempeño (NTC 121) |
| POST | `/vias/ntc/1299` | NTC1299Request | NTC1299Response | Aditivos químicos para concreto (NTC 1299 / ASTM C494) |
| POST | `/vias/ntc/1362` | NTC1362Request | NTC1362Response | Cemento hidráulico blanco (NTC 1362) |
| POST | `/vias/ntc/2017` | NTC2017Request | NTC2017Response | Adoquines de concreto para pavimentos (NTC 2017) |
| POST | `/vias/ntc/3459` | NTC3459Request | NTC3459Response | Agua para elaboración de concreto (NTC 3459) |
| POST | `/vias/ntc/3493` | NTC3493Request | NTC3493Response | Cenizas volantes y puzolanas naturales — aditivo mineral (NTC 3493 / ASTM C618) |
| POST | `/vias/ntc/3502` | NTC3502Request | NTC3502Response | Aditivos incorporadores de aire (NTC 3502 / ASTM C260) |
| POST | `/vias/ntc/3760` | NTC3760Request | NTC3760Response | Pigmentos para concreto coloreado (NTC 3760 / ASTM C979) |
| POST | `/vias/ntc/4018` | NTC4018Request | NTC4018Response | Escoria de alto horno granulada y molida (NTC 4018 / ASTM C989) |
| POST | `/vias/ntc/4024` | NTC4024Request | NTC4024Response | Prefabricados de concreto — muestreo y ensayo (NTC 4024) |
| POST | `/vias/ntc/4342` | NTC4342Request | NTC4342Response | Geotextiles — retención asfáltica (NTC 4342) |
| POST | `/vias/ntc/4924/agregado` | NTC4924AgregadoRequest | NTC4924Response | Agregados livianos para mampostería (NTC 4924 / ASTM C331) |
| POST | `/vias/ntc/4924/mamposteria` | NTC4924MamposteriaRequest | NTC4924Response | Unidad de mampostería con agregado liviano (NTC 4924) |
| POST | `/vias/ntc/5147` | NTC5147Request | NTC5147Response | Resistencia a la abrasión — arena y disco metálico (NTC 5147) |
| POST | `/vias/ntc/6008` | NTC6008Request | NTC6008Response | Terminología y clasificación de adoquines y losetas (NTC 6008) |
| POST | `/vias/pavimentos` | PavimentosRequest | PavimentoResponse · valor libre | Diseño estructural de pavimentos (AASHTO 93 adaptado) |
| GET | `/vias/salud` | — | SaludVias | Salud |
| POST | `/vias/topografia/cierre` | CierreNivelacionRequest | CierreNivelacionResponse | Tolerancia de cierre en nivelación geométrica (INVIAS/IDU/IGAC) |
