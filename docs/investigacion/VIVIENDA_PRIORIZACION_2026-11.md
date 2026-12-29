# Priorización del mejoramiento de vivienda con presupuesto limitado

**Investigación, 28 de noviembre de 2026.** Este documento evalúa una rama nueva para StructAI: ayudar a una alcaldía o una caja de compensación a decidir **qué viviendas intervenir primero** cuando no alcanza para todas. Dice qué existe, qué datos se pueden usar con licencia, qué casos sirven para validar y qué no se debe prometer. No cambia código ni producción.

## 0. El problema

Colombia tenía **3.765.616 hogares en déficit cualitativo** de vivienda según el Censo 2018 ([Minvivienda, circular de convocatoria 2025](https://minvivienda.gov.co/sites/default/files/2025-10/oct-2025-circular_convocatoria-2025-banco-mundial-1.pdf)). El programa nacional de mejoramiento focaliza con el Manual Operativo (Resolución 0466 de 2025, Anexo 1), que usa variables sociales y territoriales como el IPM municipal del DANE. **No encontramos un criterio de riesgo estructural explícito en la focalización.** Esto está pendiente de confirmar leyendo el Anexo 1 completo.

La pregunta que StructAI podría responder es otra: **con X millones, ¿qué combinación de intervenciones reduce más el riesgo de que una vivienda falle o sus ocupantes resulten heridos?** La política social decide a quién se ayuda; el cálculo técnico dice qué intervención rinde más por peso invertido. Las dos cosas se complementan, y la segunda hoy no se calcula.

## 1. Qué dice la literatura

El problema está bien planteado en ingeniería sísmica. Se formula como una optimización con restricción. Para cada edificación se elige una opción: nada, reforzamiento parcial, reforzamiento completo o reconstrucción. Se minimiza el riesgo de la cartera sin pasar del presupuesto.

- Hay modelos para carteras de escuelas en Italia con fragilidad simplificada por clase de edificación ([UCL, 18WCEE](https://discovery.ucl.ac.uk/id/eprint/10207299/1/18WCEE.pdf); [MDPI Applied Sciences 2021](https://mdpi.com/2076-3417/11/12/5539)).
- Hay modelos para mampostería no reforzada ([Penn State](https://pure.psu.edu/en/publications/an-optimal-resource-allocation-strategy-for-retrofitting-unreinfo/)) y un modelo regional con optimización robusta, que incluye la **equidad**: pérdidas esperadas parejas respecto al ingreso ([UC Berkeley](https://escholarship.org/uc/item/3588v7vg); [Berkeley ITS](https://its.berkeley.edu/publications/aligning-sustainability-and-regional-earthquake-hazard-mitigation-planning-integrating)).
- La referencia clásica es de Stanford ([1992](https://purl.stanford.edu/md997pg5304)).
- Una revisión señala un vacío: **cómo definir el presupuesto total**, no solo cómo repartirlo ([MDPI 2021](https://mdpi.com/2076-3417/11/12/5539)).

**Lo que no encontramos** en una búsqueda inicial, no sistemática: el mismo problema aplicado a **vivienda autoconstruida latinoamericana**, con costos reales de APU, y que además combine amenaza sísmica con **movimientos en masa lentos medidos por satélite**. Antes de afirmar que es novedoso se necesita una revisión sistemática.

## 2. Datos y licencias

StructAI es comercial, así que la licencia decide qué se puede usar.

| Dato | Para qué | Licencia o estado | Decisión |
|---|---|---|---|
| Déficit habitacional DANE (CNPV 2018, municipal y por cabecera) | Cuántas viviendas tienen pisos de tierra, hacinamiento, etc. | Público; hay anexos y visor municipal ([boletín 2020](https://www.dane.gov.co/files/investigaciones/deficit-habitacional/deficit-hab-2020-boletin.pdf)) | Usable **agregado**; verificar los términos de uso del DANE |
| Modelo de exposición GEM | Viviendas por tipología estructural | Abierto solo a nivel departamental y **CC BY-NC-SA** (no comercial). Colombia más fino: licencia a medida ([GEM](https://globalquakemodel.org/product/global-exposure-model), [modelo de Colombia](https://www.globalquakemodel.org/product/colombia-financial-loss-model)) | **No usable** en StructAI comercial; solo como referencia citada |
| Amenaza sísmica | Aa y Av por municipio | NSR-10 A-4 (ya integrado) | Usable |
| Movimientos en masa SGC | Amenaza por remoción en masa | Excepción consciente vigente: lo integrado, con cita y sin redistribuir | Sin capas nuevas del SGC sin revisar |
| Sentinel-1 (Copernicus) | Deformación del terreno, mm/año | Libre, incluso comercial, con aviso | Usable |
| Costos de intervención | Pesos por m² o por vivienda | APU de StructAI (precios reales en `_privado`) | Usable; no publicar precios de colegas |
| Datos por hogar (Sisbén, catastro con nombres) | — | Datos personales (Ley 1581) | **No usar.** Solo agregados por manzana o barrio |

## 3. Casos para validar

| Caso | Qué aporta | Acceso |
|---|---|---|
| Bogotá, modelación probabilista del riesgo ([GFDRR/Banco Mundial 2013](https://www.gfdrr.org/sites/default/files/publication/modelacionprobabilistaparalagestiondelriesgodedesastre_elcasodebogotacolombia_reduced.pdf)) | Pérdida anual esperada por tipología: un orden de magnitud contra el cual comparar | PDF público; derechos del Banco Mundial (citar, no copiar) |
| Barrancabermeja, riesgo de vivienda (EAFIT 2018) | Pérdida anual esperada ≈ 0,32 % del valor expuesto, a verificar en el texto | [Repositorio EAFIT](https://repository.eafit.edu.co/bitstreams/e91eef59-ddd0-490d-b799-a3124836c9ab/download) |
| Antioquia, exposición de vivienda en 125 municipios (EAFIT) | Distribución de tipologías | [Repositorio EAFIT](https://repository.eafit.edu.co/bitstreams/1beac8af-d0bd-4602-bd34-2b229dda8c57/download) |
| GAR 2015 (Cardona, Ordaz y otros) | Método de pérdida anual esperada y pérdida máxima probable | [CORE](https://core.ac.uk/download/41779831.pdf) |

La validación compararía el orden de intervención y el riesgo reducido contra lo que se obtiene con el método publicado. **No hay un "valor verdadero" de priorización.** Por eso el criterio sería de consistencia con el método publicado, no de exactitud.

## 4. Caso local: la ladera suroccidental de Barranquilla

Es el caso más fuerte para empezar, porque reúne todo el problema en la ciudad del responsable:

- Ingeominas (hoy SGC) identificó en 2011 **65 movimientos en masa que afectan 67 barrios**. La ladera occidental es **el 30,8 % del área urbana**. Hay colapsos de viviendas desde los años setenta, sobre arcillas marinas ([El Heraldo 2017](https://www.elheraldo.co/barranquilla/2017/04/23/identifican-19-barrios-con-riesgo-ante-ola-invernal-351573/), [Las2orillas](https://www.las2orillas.co/?p=224772)).
- En La Niña 2010–2011 se censaron **9.924 viviendas afectadas, 2.581 destruidas**.
- Hay fallos judiciales de reubicación ([Corte Constitucional T-501/12](https://www.corteconstitucional.gov.co/relatoria/2012/T-501-12.htm)). El edificio Privilegios, en Campo Alegre, se desplomó en noviembre de 2024; había sido desalojado catorce años antes por agrietamiento ([El Heraldo 2024](https://www.elheraldo.co/atlantico/barranquilla/2024/11/28/el-edificio-privilegios-que-se-desplomo-en-campo-alegre-habia-sido-desalojado-hace-14-anos/)).
- El Distrito tiene un plan de laderas con zonificación 1:5000 asesorada por el SGC ([Alcaldía](https://barranquilla.gov.co/documento/plan-de-laderas/?version=1)). Hay que revisar su licencia antes de usarlo.

**Pregunta medible y retrospectiva:** ¿la serie Sentinel-1 (desde 2014) muestra deformación acumulada en Campo Alegre **antes** del colapso de 2024? Hay métodos publicados que pasan de la deformación InSAR al riesgo de la edificación:

- clasificación de edificios por patrón de deformación en Roma ([Remote Sensing 2025](https://doaj.org/article/09f1edd7087049f180a0b6c8430d9eac));
- curvas de fragilidad por asentamiento en Pistoia ([PMC 2020](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7294418/));
- distorsión angular en Hong Kong y Shenzhen ([JAG 2022](https://doaj.org/article/a9678ec172f14beb9f0c4d51ad20ada8)).

La pregunta se preregistra antes de procesar una sola imagen.

**Límites:**
- InSAR mide en la línea de vista del radar, no la vertical.
- En zonas con vegetación o cerca de la costa pierde coherencia ([Geosciences 2021, Caribe colombiano](https://0-www-mdpi-com.brum.beds.ac.uk/2076-3263/11/7/300)).
- Las casas pequeñas de un piso dan pocos puntos de medición.
- Un resultado negativo («no se veía») también se publica.

## 5. Diseño propuesto

`motor-priorizacion`, con el contrato `ResultadoMotor` de siempre.

- **Entrada:** una cartera agregada por barrio o manzana. Para cada grupo: tipología, número de viviendas, vulnerabilidad (desde `motor-vulnerabilidad-vivienda`), amenaza sísmica, amenaza por remoción en masa y, opcionalmente, la velocidad de deformación InSAR. También las opciones de intervención con su costo (APU) y el presupuesto.
- **Cálculo:**
  1. Riesgo de cada grupo con y sin intervención.
  2. Selección por programación entera (mochila con opciones excluyentes) usando una librería con licencia permisiva.
  3. Curva de presupuesto contra riesgo reducido.
  4. Restricción opcional de equidad entre barrios.
- **Salida:**
  - orden de intervención;
  - riesgo reducido por millón invertido;
  - la curva;
  - qué supuesto pesa más, con un análisis de sensibilidad.
- **Aviso:** *orienta la priorización técnica; no asigna subsidios ni reemplaza la inspección ni el estudio de cada vivienda.*
- **En el grafo:** consume la salida de vulnerabilidad y de los APU. Es la cadena que la conversación sugeriría como próximo paso ([asistencia conversacional](ASISTENCIA_CONVERSACIONAL_2026-11.md)).

## 6. Riesgos y lo que no se promete

- **Dar a entender que una casa es "segura".** Ninguna salida dice que una vivienda es segura ni habitable. Solo da un orden relativo dentro de la cartera.
- **Sesgo.** Optimizar solo el riesgo reducido por peso favorece las viviendas baratas de reforzar y puede dejar atrás las más pobres. Por eso la equidad es una restricción explícita, no un detalle.
- **Datos personales.** Solo agregados. Ningún nombre, cédula ni dirección.
- **Fragilidad importada.** Las curvas de otros países no representan la autoconstrucción del Caribe. El informe tiene que decir de dónde salen y qué tan incierto es eso.

## 7. Fases

| Fase | Qué | Criterio (a preregistrar) |
|---|---|---|
| V0 | Revisión sistemática corta: ¿alguien ya hizo priorización con InSAR y vivienda informal? | Se documenta el resultado, sea cual sea |
| V1 | `motor-priorizacion` con cartera sintética y pruebas derivadas a mano (mochila pequeña resuelta por enumeración) | Coincide con la enumeración exhaustiva en todas las carteras de prueba |
| V2 | Reproducir el orden de magnitud de un caso publicado (Bogotá o Barrancabermeja) | Dentro del rango declarado por el estudio |
| V3 | Retrospectiva InSAR de Campo Alegre 2014–2024, en el repo de geodinámica | Pregunta y umbral preregistrados; se publica también si sale negativo |
| V4 | Cartera piloto de la ladera suroccidental con datos agregados | Solo después de V2 y V3 |

## 8. Estado al 2026-11-28

| Fase | Estado |
|---|---|
| V0 | Hecha (#386): con la estrategia preregistrada no se encontró un trabajo que combine las tres piezas |
| V1 | Hecha (#387): el óptimo coincide con la enumeración exhaustiva |
| V2 | Cerrada sin caso reproducible (#379, #393). La calculadora de fragilidad queda verificada solo analíticamente |
| V3 | Sin empezar (geodinámica#24) |
| V4 | Corrida piloto como ejercicio de método (#380) |

**V2.** Se revisaron cuatro casos:
- Sabana Centro (NHESS 2023) y Manizales (IJDRS 2017) publican resultados, pero sus entradas (fragilidad o vulnerabilidad e intensidad) solo aparecen en figuras.
- Barrancabermeja (EAFIT 2018) y Bogotá (Banco Mundial 2013) no tienen licencia CC BY.

Hallazgo: en Colombia los estudios de riesgo sísmico de vivienda publican resultados, no entradas reutilizables.

**V4.** Datos usados, todos solo en local y sin redistribuir:
- DANE, déficit por manzana (CNPV 2018), con excepción solo para investigación;
- DANE, localidades;
- zonificación Ingeominas 2011 1:5000, publicada como capa pública en el ArcGIS Online de la Alcaldía de Barranquilla, con la excepción SGC.

Resultados:
- **Déficit:** Suroccidente reúne el 38 % de los hogares en déficit de la ciudad (29.836 de 79.089).
- **Escala:** la capa nacional 1:100.000 del SGC da 0 % de amenaza Alta en el área construida de Suroccidente. La zonificación 1:5000 distingue claramente la ladera. La prueba de sanidad de Campo Alegre pasa: 31,8 % del área en Alta o Muy Alta, frente a una mediana de 0,8 %.
- **Cartera piloto:** 71 secciones y 12.162 hogares, con dos opciones supuestas (mejoramiento y reasentamiento). Reduce el 11,6 %, 21,9 % y 31,1 % del índice con 20, 50 y 100 mil millones de COP. Es inestable ante ±20 % en dos de los tres presupuestos.
- **Hallazgo de modelo:** contra la remoción en masa, la intervención eficaz es la estabilización por zona, no por vivienda. El motor necesita intervenciones por grupo, con costo fijo y efecto compartido.
