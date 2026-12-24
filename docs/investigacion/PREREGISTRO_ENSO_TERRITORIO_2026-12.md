# El Niño 2026-27 y el territorio: auditoría de duplicados y preregistro

Fecha: 2026-12-23. Ciclo DVT. Ideas de Wilmer Pérez, reformuladas para poder fallar. Sigue el [protocolo de Graduación](../hipotesis/PROTOCOLO_GRADUACION.md) y la [guía de generación](GENERACION_DE_HIPOTESIS.md).

Las hipótesis pendientes viven aquí y en sus issues. Solo entran al registro central cuando tienen resultado.

## 1. Lo que ya se midió y no se repite

| Ya hecho | Resultado | Consecuencia aquí |
|---|---|---|
| Lluvia municipal frente a ONI, 1981-2024 (`scripts/satelite/PROTOCOLO_ANALISIS.md` §15) | Caribe: El Niño seca (δ = −0,24) y La Niña moja (γ = +0,41); R² fuera de muestra 0,15 [0,06; 0,23]; asimetría no concluyente | No se vuelve a preguntar si El Niño seca. Se pregunta **dónde** seca más |
| `DVT-H4A-ENSO` y `DVT-H4B-ENSO` | Hay efecto en las crecientes, pero no mejora el pronóstico | El ONI no se usa como pronosticador de crecientes |
| `DVT-CLIMA-NL`, `DVT-H2-ED-ONI` | El rezago no lineal y el umbral ajustado por ONI no mejoran | No se repiten |
| `DVT-T1-LLUVIA5D`, `DVT-RESCATE-603` | La lluvia de 5 días es la línea base de los movimientos en masa | EN3 debe superarla |
| `DVT-CHIRPS-B` | Corregir CHIRPS no arregla las lluvias fuertes | EN2 usa estaciones, no CHIRPS |
| `DVT-PA2-629` | La pendiente municipal ya explica las crecientes súbitas del Caribe | EN2 y EN6 la descuentan |
| #611, #432, #181, #183 | Abiertos: ENSO por fase, freático costero, acuíferos, IDF | Se enlazan, no se duplican |

## 2. Correcciones a las ideas de partida

1. **Los alisios.** Soplan de este a oeste. En El Niño se debilitan y el agua cálida del Pacífico avanza hacia el **este**.
2. **La brisa y los alisios en el Caribe colombiano.** El chorro del Caribe se debilita en la primera mitad del año y se **fortalece** en la segunda. Un solo mecanismo no sirve para todo el año, así que EN1 separa las dos mitades.
3. **La NSR-10 no fija una profundidad mínima en metros para arcillas.** H.4.6(b) pide llegar hasta donde no influyan los cambios de humedad. H.9.1.1 ya nombra a El Niño y La Niña. El error posible es del estudio que toma una zona activa **estacional** normal, no de la norma.
4. **Primeras lluvias y resistencia no drenada.** Al mojarse un talud seco se pierde succión y entra agua a presión por la grieta. Eso se analiza con esfuerzos efectivos; Su no describe ese instante.
5. **Dos ideas se contradicen.** Si el suelo se sella, la primera lluvia escurre. Si se agrieta, la primera lluvia entra. En la misma arcilla no pueden dominar ambas: es la prueba que más enseña (EN2b frente a EN3).
6. **La Niña no es el espejo exacto.** Nuestra medida de asimetría no es concluyente, y las grietas, la cobertura y los sedimentos tienen memoria.
7. **Un satélite no ve fracturas ni acuíferos.** Ve humedad, vegetación, relieve y deformación. Un paleocauce es candidato hasta que lo confirme un sondeo, una perforación o un pozo.

## 3. Hipótesis

Regla común: IC95 por bloques, Holm dentro de cada issue y línea base simple. Si faltan datos o potencia, el veredicto es NO_EVALUABLE.

| Id | Enunciado comprobable | Línea base | Se rechaza si | Datos | Estado |
|---|---|---|---|---|---|
| **EN1** | En años El Niño, la lluvia anual cae más en municipios planos costeros que en serranías y piedemontes cercanos (≥ 5 puntos) | Misma caída en ambos | Ver §4 | Copia local de CHIRPS, DEM, ONI | Evaluada: [no confirmada](RESULTADOS_EN1_NINO_RELIEVE.md) |
| **EN2** | En los meses de transición de años El Niño, los días con lluvia caen en proporción más que el percentil 95 de los días lluviosos | Ambos caen igual | El IC de la diferencia de razones incluye 0 | Pluviómetros IDEAM con ≥ 30 años | Falta la serie diaria |
| **EN2b** | A igual lluvia y suelo, el coeficiente de escorrentía de las tres primeras tormentas tras la sequía es mayor que el de las siguientes | Número de curva con humedad antecedente | Es igual o menor | Infiltrómetro o cuenca aforada | Requiere campo |
| **EN3** | En arcillas plásticas, el FS del talud vial baja en las primeras lluvias antes de que se sature la superficie, y los eventos por mm de lluvia superan a los de años neutros | Lluvia de 5 días | No supera la línea base, o la superficie se satura primero | SIMMA con fecha, IGAC, grietas y succión medidas | Requiere campo |
| **EN4** | La sequía satelital acumulada ordena la profundidad de desecación medida mejor que la zona activa estacional del estudio de suelos | Zona activa estacional | No mejora el error fuera de muestra | Humedad con profundidad en ≥ 15 sitios; Sentinel-1 | Requiere campo |
| **EN5** | Una subida del nivel de descarga observada en la costa reduce ≥ 10 % la capacidad de un colector pluvial y causa desborde con lluvia menor que la de diseño | Descarga libre | La reducción es < 10 % en los casos reales | Mareógrafo de Cartagena, cotas de descarga | El cálculo es viable; faltan cotas |
| **EN6** | A igual caudal, la concentración de sedimentos es mayor en el año posterior a una pérdida fuerte de cobertura por El Niño | Curva de calibración sedimento–caudal | El residuo no cambia | IDEAM sedimentos, NDVI | Falta la serie |
| **EN7** | En La Mojana, la vegetación que sigue verde en el pico de la sequía señala paleocauces arenosos con agua somera | Distancia al caño actual y cota | No supera el AUC de la línea base en pozos reservados | Sentinel-1 y 2, DEM, inventario de pozos | Falta pedir los pozos |
| **EN8** | Los rompederos históricos del Cauca coinciden con cruces de paleocauces o lineamientos más que puntos al azar del dique | Curva externa y ancho del cauce | El IC de la razón incluye 1 | Catálogo de roturas, Landsat desde 1984 | Potencia baja: pocas roturas |
| **EN9** | Cerrar Caregato con caudal de La Niña traslada la carga: sube ≥ 0,10 m el nivel en otro centro poblado o rompedero | Situación actual | La subida es menor en todos los puntos | Modelo 2D calibrado del Fondo Adaptación | Falta comprobar el acceso |
| **EN10** | En roca, los pozos cercanos a lineamientos rinden más que los de igual pendiente y distancia al drenaje | Pendiente y drenaje | El efecto desaparece al descontarlos | Inventario del SGC | Continúa #181 |

EN8 no parte de cero: el libro *La Mojana: sistema acuífero* (Uniremington y Universidad de Córdoba, 2025) reporta que las roturas del dique coinciden con áreas de deformación neotectónica muy alta. Aquí se prueba contra puntos al azar y contra la hidráulica del río.

## 4. Protocolo congelado de EN1

Escrito antes de calcular el contraste. **Exposición previa:** la lluvia y el ONI ya se analizaron por municipio (§1), pero nunca separados por relieve. Los estratos se eligieron mirando solo el relieve. Por esa exposición, EN1 no puede graduar un motor por sí sola.

- **Unidad:** municipio. No es una microcuenca: CHIRPS tiene celdas de unos 5 km y no la resuelve.
- **Plano costero:** pendiente mediana < 3 %, cota p90 < 100 m y centroide a ≤ 60 km de la costa.
- **Serranía o piedemonte cercano:** cota media < 1000 m, cota p90 ≥ 100 m, pendiente p90 ≥ 15 % y centroide a ≤ 100 km del centroide de algún municipio plano costero.
- **Año:** junio a mayo, 1981-82 a 2023-24 (43 años). **El Niño:** ONI de diciembre-enero-febrero ≥ 0,5. **La Niña:** ≤ −0,5. **Neutro:** el resto.
- **Medida:** R = lluvia del año / media de los años neutros del mismo municipio, promediada por estrato. D = R(plano) − R(serranía).
- **Contraste:** Δ = media de D en años El Niño menos media de D en años neutros. La hipótesis dice Δ ≤ −0,05.
- **Dos pruebas con Holm:** (a) todo el Caribe; (b) solo Atlántico, el caso que dio origen a la idea.
- **Incertidumbre:** bootstrap de años (10.000) y permutación de las etiquetas El Niño/neutro (10.000, una cola). Semilla 20261223.
- **Veredicto, por prueba:**
  - CONFIRMADA: Δ ≤ −0,05, IC95 bajo 0, p de Holm < 0,05 y mismo signo en 1981-2002 y 2002-2024.
  - EN_CONTRA: IC95 sobre 0.
  - NO_CONCLUYENTE: el IC95 contiene 0 y también −0,05.
  - NO_CONFIRMADA: lo demás.
- **Descriptivo:** junio-noviembre y diciembre-mayo por separado, La Niña y sensibilidad a 40 y 80 km de la costa.

## 5. La Mojana: qué dice la evidencia y dónde podemos aportar

- **Lo anunciado (21-12-2026, según prensa):** protección de San Jacinto del Cauca, canal de La Esperanza, dique-vía de unos 1,6 km y cierre de Caregato al final, por $184.600 millones; y un plan integral de $5,3 billones. Los plazos van de mayo de 2027 a noviembre de 2028.
- **Lo que advierte un documento oficial de 2023** (CONFIS, DGPPN 24, págs. 9-10): no era recomendable seguir interviniendo el dique sin un análisis integral. Compara cinco alternativas; dos incluyen 18 rompederos controlados y otra 33 conexiones reguladas con el río.
- **El terreno se hunde y se rellena:** el libro del acuífero recopila tasas de subsidencia de 1 a 4,5 mm/año, y la pendiente es mínima (29,5 m en 122 km).
- **Ya existe un modelo:** 2D, 1,1 millones de hectáreas, LiDAR y batimetría, con enlaces de descarga en la página del Fondo Adaptación (no abiertos todavía).

No tiene sentido hacer otro modelo hidráulico. El aporte de StructAI es de **verificación independiente**:
1. comprobar con el modelo existente si el cierre traslada el problema (EN9);
2. marcar paleocauces bajo el trazado del dique-vía, donde hay tubificación y asentamiento diferencial (EN7 y EN8);
3. seguir la mancha de agua y la deformación con Sentinel-1 antes, durante y después;
4. revisar cimentación, taludes, volúmenes y costos con los motores que ya existen.

StructAI orienta y no autoriza: ninguna conclusión reemplaza los estudios del Fondo Adaptación, la UNGRD o el IDEAM.

## 6. Lo urgente

Los satélites guardan su archivo; el terreno no. La sequía es la única ventana para medir grietas, humedad con la profundidad y nivel en aljibes. Conviene hacerlo entre enero y abril de 2027 y repetir en los mismos puntos tras las primeras lluvias. Sin esa medida, EN2b, EN3 y EN4 esperan al próximo El Niño fuerte.

## 7. Fuentes

- [OMM, octubre de 2026](https://wmo.int/news/media-centre/sea-surface-temperatures-reflect-strengthening-el-nino) y [OMM, diciembre de 2026](https://wmo.int/es/media/press-release/el-episodio-sin-precedentes-de-el-nino-continuara-al-menos-hasta-marzo-de-2027)
- [El Universal](https://www.eluniversal.com.co/regional/bolivar/2026/12/21/abelardo-de-la-espriella-anuncia-cierre-de-caregato-y-plan-integral-de-la-mojana/) y [El Heraldo](https://www.elheraldo.co/colombia/2026/12/21/las-cuatro-soluciones-que-anuncio-el-presidente-para-superar-el-problema-del-boquete-de-cara-e-gato-en-la-mojana/), 21-12-2026
- [CONFIS, documento DGPPN 24 de 2023](https://www.minhacienda.gov.co/documents/d/portal/documento-dgppn-no-24-vvff-la-mojana-1-1-bll?download=true)
- [La Mojana: sistema acuífero (2025)](https://uniremington.edu.co/wp-content/uploads/2025/03/sistema-acuifero-mojana.pdf)
- [Fondo Adaptación, La Mojana](https://www.fondoadaptacion.gov.co/index.php/macroproyectos/la-mojana)
- NSR-10, H.4.6, H.9.1.1, H.9.1.2 y H.9.1.4
