# Preregistro: ¿lluvia media o aguacero máximo para estimar crecientes en Colombia? (2026-12-29)

Se sube **antes de descargar la lluvia diaria** de las cuencas. Programa congelado: `scripts/hidro/lluvia_maxima_colombia.py`.

## De dónde sale la pregunta

En Brasil y Chile, el máximo diario de lluvia de cada año, promediado, quitó más error que la lluvia media anual (36,6 % frente a 20,6 %, y 72,6 % frente a 65,5 %). Se vio **después** de abrir los datos, así que es solo una pista.
Nuestro modelo de Colombia (M1) usa la media anual. La idea no es nueva: el diseño de drenaje ya trabaja con lluvias intensas.

## Datos

- **Crecientes:** las mismas de [`RESULTADOS_REAJUSTE_470.md`](RESULTADOS_REAJUSTE_470.md), con área revisada, a partir del máximo anual del IDEAM.
- **Lluvia:** CAMELS-COL (Jimenez y otros, CC BY 4.0, doi:10.5281/zenodo.23598410), archivo `04_CAMELS_COL_Hydrometeorological_data.zip`. Es lluvia diaria promediada en cada cuenca. El programa no lee su columna de caudal.
- **Estaciones:** las 267 que están en ambas fuentes: 163 andinas, 57 pacíficas, 20 caribes, 17 de la Orinoquia y 10 amazónicas.
- **Media** y **máximo** salen de la misma serie y de los mismos años: los que tienen 330 días o más, con un mínimo de 10 años. Así la comparación es pareja.

## Modelos y validación

ln Q = a + b ln A + los términos de lluvia: *media*, *máxima* o *ambas*. Cada estación se estima sin ella, sin las de su mismo río y sin las que están a menos de 50 km. Los IC 95 % se remuestrean por bloques de 1°.

## Hipótesis (T = 10 años, error cuadrático en logaritmo)

- **H1 (principal).** La máxima se equivoca menos que la media.
- **H2.** Usar ambas se equivoca menos que usar solo la media.
- **H3 (utilidad).** H1 o H2 se confirma **y** quita al menos 5 % del error cuadrático.

*Confirmada:* el IC queda por debajo de 0. *En contra:* queda por encima. *No concluyente:* lo cruza. Con menos de 200 estaciones no se evalúa.
**Predicción: H1 y H2 se cumplen.**

## Qué tan capaz es la prueba (200 simulaciones por caso, con las cuencas reales y crecientes inventadas)

| Lo que pasa de verdad | H1 confirmada | H1 en contra | H2 | H3 |
|---|---:|---:|---:|---:|
| Manda la media | 0,5 % | 51 % | 1 % | 1 % |
| La lluvia no importa | 2 % | 2 % | 1 % | 1 % |
| Manda la máxima, efecto moderado (quita 10 %) | **56 %** | 1 % | 55 % | 60 % |
| Manda la máxima, efecto fuerte (quita 26 %) | **87 %** | 0 % | 91 % | 92 % |

Un «sí» es difícil de obtener por azar. **Un «no concluyente» no descarta la idea**: si el efecto es moderado, la prueba lo pasa por alto casi la mitad de las veces. La razón es que en Colombia las dos lluvias se parecen mucho
(correlación de 0,88 entre 1.120 municipios, CHIRPS 1998–2018).

El criterio se escogió con estas simulaciones: el error absoluto detectaba el efecto moderado el 47 % de las veces y el cuadrático cerca del 56 %.

## Qué decide

| Resultado | Consecuencia |
|---|---|
| H3 confirmada | Se propone el modelo nuevo a revisión humana junto con M1 (#1562). El motor no cambia solo |
| H1 o H2 confirmada, pero no H3 | Se documenta; M1 sigue igual, porque la mejora no paga la complejidad |
| No concluyente | M1 sigue igual. No se prueban otras lluvias con estas estaciones para hacerlo pasar |
| H1 en contra | M1 queda reforzado y la pista de Brasil y Chile no se traslada a Colombia |

**Calificación fijada antes:** como mucho 2 de 5. La idea es conocida y las crecientes ya se usaron para ajustar M1.

## Se informa sin decidir

Los otros periodos de retorno (2, 5, 25 y 50 años), cada región con 30 o más estaciones, el ancho del intervalo y el mismo análisis con la lluvia media que usa hoy M1.

## Lo ya visto y límites

- Las crecientes de Colombia ya se usaron; su relación con la lluvia **máxima** no se ha mirado. De CAMELS-COL se leyó el índice del archivo y los primeros 9 días de una estación, para comprobar que traía lluvia.
- La lluvia satelital suaviza los aguaceros, y más en cuencas pequeñas de montaña. Si la máxima pierde, puede ser por el producto y no por la física.
- Es lluvia de un día entero. Las crecientes de cuencas pequeñas dependen de lluvias de minutos u horas.
