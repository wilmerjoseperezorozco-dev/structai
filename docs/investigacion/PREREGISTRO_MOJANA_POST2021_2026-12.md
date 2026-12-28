# La Mojana después de 2021: sedimento, niveles, dique y valoración (EN11–EN18)

Fecha: 2026-12-23. Ciclo DVT. Ideas de Wilmer Pérez, reformuladas para poder fallar. Continúa el [preregistro EN1–EN10](PREREGISTRO_ENSO_TERRITORIO_2026-12.md) y sigue el [protocolo de Graduación](../hipotesis/PROTOCOLO_GRADUACION.md).

**Qué se había visto al escribir esto:** la lista de estaciones, las fechas que cubre cada serie y los primeros y últimos renglones de cada archivo. No se había comparado ningún período.

## 1. Lo que cambia frente a la idea original

1. **Turbidez no es sedimentación.** El NDTI ve sedimento en la superficie del agua, no el que queda en el lecho. Un río más claro puede estar soltando su carga o recibiendo menos.
2. **SWOT no tiene «antes».** Su órbita científica empezó en julio de 2023 y el boquete es de agosto de 2021. Sirve para vigilar, no para comparar antes y después. Las estaciones del IDEAM sí cubren los dos lados.
3. **Dos ideas compiten.** «El lecho sube aguas abajo» y «aguas abajo falta sedimento» pueden darse juntas: llega menos carga, pero el río con menos agua tampoco la mueve. Se miden por separado.
4. **Achí y Guaranda están antes que Magangué en el río.** Que el pico llegue allá primero se cumple siempre, así que no prueba nada. Lo comprobable es **cuánto** sube.
5. **El satélite no mide la presión del agua en el suelo.** Mide la lámina de agua. La carga bajo el dique necesita piezómetros.
6. **«Único óptimo» no se puede demostrar** para todos los escenarios. Se pregunta qué alternativa gana y en qué porcentaje de los escenarios.

## 2. Hipótesis

| Id | Enunciado comprobable | Se rechaza si | Datos | Estado |
|---|---|---|---|---|
| **EN11** | Para el mismo caudal, el nivel en Las Varas (aguas abajo) subió ≥ 0,25 m después de agosto de 2021, más que en Las Flores (aguas arriba) | Ver §3 | IDEAM diario | Evaluada: [no evaluable](RESULTADOS_MOJANA_POST2021.md) |
| **EN12** | El sedimento que llega a Las Varas cayó ≥ 10 % más que el agua | Ver §3 | IDEAM mensual | Evaluada: [no evaluable](RESULTADOS_MOJANA_POST2021.md) |
| **EN13** | Con el río alto, el boquete mantiene el nivel ≥ 0,10 m más bajo en Las Varas y en Achí de lo que tendría con el dique cerrado | Ver §3 | IDEAM diario | Evaluada: [no concluyente](RESULTADOS_MOJANA_POST2021.md) |
| **EN14** | Las roturas entre Colorado y Las Brisas ocurren sin que el agua pase sobre la corona, y se concentran donde el dique cruza paleocauces arenosos | La mayoría ocurre con agua sobre la corona, o los cruces no superan a la curva externa del meandro | Fecha y sitio de cada rotura, cota de corona, sondeos | Faltan cotas y sondeos |
| **EN15** | Al sumar cultivos, pesca y ciénagas, el dique retirado con compuertas (5) supera a prolongar hasta Pinillos (3) en ≥ 90 % de los escenarios | Gana en < 90 % | Valores por hectárea, área afectada y costo de obras | Faltan los valores; umbral en §4 |
| **EN16** | Las vías y los jarillones informales explican más saltos de la mancha de agua que el dique oficial | Su efecto por km es menor o igual | Sentinel-1, relieve, inventario de vías | Falta el inventario |
| **EN17** | Una ciénaga seca aumenta la temperatura superficial de día en su borde (≤ 1 km) ≥ 1 °C frente a la misma ciénaga con agua, descontando el calor regional | < 1 °C o el IC incluye 0 | MODIS o Landsat, máscara de agua | Viable |
| **EN18** | El terreno se mueve con el nivel del agua: baja con la carga y las arcillas suben al mojarse; el signo cambia según el suelo | No hay relación con el nivel tras quitar la tendencia | Radar de banda L, GNSS, suelos IGAC | Serie NISAR todavía corta |

EN13 responde con datos una parte de EN9. EN14 comparte catálogo con EN8. «¿Qué pasa cuando un suelo agrietado recibe la primera tormenta?» ya es EN2b y EN3; «¿dónde estaba el Cauca hace 500 años?» amplía EN7: el satélite ordena cauces viejos y nuevos, pero la edad la dan el carbono 14 o la luminiscencia.

## 3. Protocolo congelado de EN11, EN12 y EN13

**Estaciones.** Las Flores (25027270, Nechí) aguas arriba del boquete; Las Varas (25027200), Achí (25027160) y Tres Cruces (25027640) aguas abajo; Magangué (25027680) como control del remanso del Magdalena. Se supone que Caregato, entre Nechí y San Jacinto del Cauca, queda entre Las Flores y Las Varas.

**Períodos**
- Entrenamiento: 2015-01-01 a 2019-12-31.
- Placebo: 2020-01-01 a 2021-07-31.
- Abierto 1: 2021-09-01 a 2022-12-31.
- Abierto 2: 2024-06-01 en adelante.
- Se excluyen 2023 y los primeros meses de 2024: hubo obras y no hay fecha segura de cierre.

**Incertidumbre:** bootstrap por meses completos, 4.000 repeticiones, semilla 20261223. Holm dentro de cada hipótesis.

**EN13 (solo niveles, no depende de curvas de gasto).**
- Modelo con días de entrenamiento: nivel aguas abajo = f(nivel de Las Flores, su cuadrado, nivel de Magangué). El rezago de Las Flores, de 0 a 5 días, se elige en el entrenamiento.
- Δ = nivel esperado con el dique cerrado − nivel observado, en días en que Las Flores supera su percentil 75 del entrenamiento.
- Compuerta: si en el placebo |mediana de Δ| ≥ 0,10 m, el modelo no es estable y la estación queda NO_CONCLUYENTE.
- CONFIRMADA si en Las Varas y Achí Δ ≥ 0,10 m e IC95 > 0 en Abierto 1, con p de Holm < 0,05. EN_CONTRA si ambos IC están bajo 0. Con una sola estación o un IC que incluya a la vez 0 y 0,10, NO_CONCLUYENTE. Lo demás, NO_CONFIRMADA.
- Abierto 2 es la réplica: se informa y no cambia el veredicto.
- Δ mezcla el agua que se desvía y los cambios del lecho. No es una predicción de la obra anunciada.

**EN11.**
- Curva nivel–caudal por estación en 2015-2019; Δz = mediana de (nivel observado − nivel de la curva para el mismo caudal) en Abierto 1 y 2, solo dentro del rango de caudal del entrenamiento.
- Compuerta: el IDEAM calcula el caudal diario **a partir del nivel**. Si en ≥ 80 % de los días el caudal publicado sale de la misma curva anterior a la rotura (error < 1 %), la curva no se actualizó y el veredicto es NO_EVALUABLE.
- CONFIRMADA si Δz(Las Varas) ≥ 0,25 m y supera a Δz(Las Flores), con IC95 de la diferencia > 0, en los dos períodos abiertos.

**EN12.**
- C = transporte mensual / caudal medio mensual. Se compara C(Las Varas)/C(Las Flores) antes y después.
- Compuerta: si el transporte publicado es función casi exacta del caudal (R² > 0,99 en log–log dentro de cada año, mediana), no es una medición independiente y el veredicto es NO_EVALUABLE.
- CONFIRMADA si la razón baja ≥ 10 % e IC95 < 0.

**Descriptivo para EN14:** percentil del nivel en Las Flores en las dos roturas con fecha, 2021-08-27 y 2024-05-06. Son dos casos: no dan veredicto.

## 4. EN15: cuánto tendría que valer una ciénaga

Cálculo directo con las pérdidas anuales esperadas en edificaciones del Plan de Acción de 2016 (Gráfico 9, pág. 70), en millones de pesos de ese estudio:

| Comparación | Diferencia por año | Qué significa |
|---|---|---|
| Alternativa 5 (177.996) − 3 (143.548) | 34.448 | El dique retirado solo supera a prolongar hasta Pinillos si evita más de esta pérdida en cultivos, pesca y ciénagas |
| Alternativa 5 − 1, no intervenir (166.601) | 11.395 | También debe superar a no tocar el dique, sin contar el costo de la obra |
| Alternativa 5 − 4, derivación en el dique actual (175.579) | 2.417 | La alternativa 4 es casi igual: «único óptimo» no se sostiene con estos datos |

Repartido en 100.000 hectáreas afectadas, el primer umbral equivale a unos 344.000 pesos por hectárea al año. No encontramos un valor publicado por hectárea para La Mojana: es el dato que decide la hipótesis.

## 5. Límites

Todos los datos recientes del IDEAM están marcados como «Preliminar». Un cambio del cero de la mira se vería igual que un cambio del río; por eso existen el placebo y el control aguas arriba. StructAI orienta y no reemplaza al IDEAM, al Fondo Adaptación ni a la UNGRD.

## 6. Fuentes

- Series del IDEAM: `https://datos.ideam.gov.co/s3-estacionesideam`, `observaciones/historicos/csv/`
- [UNGRD, Resolución 0771 de 2024](https://portal.gestiondelriesgo.gov.co/Documents/Resoluciones/RESOLUCION-0771-DEL-04-DE-SEPTIEMBRE-2024.pdf): fechas de rotura
- [Fondo Adaptación, Plan de Acción Integral de La Mojana](https://www.fondoadaptacion.gov.co/index.php/macroproyectos/la-mojana)
- [NASA ARSET, preguntas sobre SWOT](https://earthdata.nasa.gov/s3fs-public/2025-06/arset-swot-part1-qa.pdf) y [datos de NISAR](https://asf.alaska.edu/notices/nisar-l-band-data-now-publicly-available/)
