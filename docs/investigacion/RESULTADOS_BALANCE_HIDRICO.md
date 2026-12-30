# Resultados: humedad previa, caudales mínimos y terreno en Colombia (2026-12-29)

Preregistro: [`PREREGISTRO_BALANCE_HIDRICO_2026-12.md`](PREREGISTRO_BALANCE_HIDRICO_2026-12.md), subido en el commit `1e56f673` antes de abrir el caudal de las cuencas de comprobación. Una corrida, sin cambiar programas ni criterios.

**En una frase:** se confirmaron 6 de 9 hipótesis en 145 cuencas que no se habían mirado. Para predecir la creciente de un aguacero pesa más lo mojado que estaba el terreno que el propio aguacero visto por satélite.

## Veredictos

155 cuencas de búsqueda y 145 de comprobación, con 17.495 aguaceros. Salieron 43 cuencas por los filtros fijados antes.

| Hipótesis | Error que quita [IC 95 %] | Veredicto |
|---|---|---|
| **H1.** Balance previo frente a aguacero y época | 12,4 % [8,5; 16,6] | **CONFIRMADA** |
| **H2.** Balance frente al índice simple de lluvia previa | 4,6 % [1,5; 7,6] | **CONFIRMADA** |
| **H3.** Lluvia de los tres meses secos, para el caudal mínimo | 16,9 % [4,1; 33,5] | **CONFIRMADA** |
| **H4.** Todo el terreno, para el caudal mínimo | 21,7 % [−1,4; 36,7] | NO CONCLUYENTE |

| Relación con el terreno | Correlación [IC 95 %] | p | Veredicto (Holm) |
|---|---|---:|---|
| **H5a.** Más roca sedimentaria, menor caudal mínimo | −0,26 [−0,45; −0,05] | 0,004 | **CONFIRMADA** |
| **H5b.** Más andisoles, mayor caudal mínimo | +0,01 [−0,19; +0,25] | 0,46 | NO CONFIRMADA |
| **H5c.** Más roca sedimentaria, más respuesta a la lluvia previa | +0,16 [−0,11; +0,39] | 0,13 | NO CONFIRMADA |
| **H5d.** Más bosque, menos respuesta | −0,51 [−0,65; −0,35] | 0,0002 | **CONFIRMADA** |
| **H5e.** Mayor número de curva, más respuesta | +0,48 [+0,32; +0,62] | 0,0002 | **CONFIRMADA** |

## Crecientes

Qué parte de la variación entre aguaceros de una misma cuenca se explica:

| Con qué | Explica |
|---|---:|
| Solo el aguacero | 1,7 % |
| Aguacero y época del año | 11,2 % |
| Más lluvia previa | 18,4 % |
| Más el balance completo | **22,2 %** |

Con el mismo aguacero, el caudal es unas **2,0 veces mayor** cuando viene de semanas lluviosas (percentil 90) que cuando viene de semanas secas (percentil 10). Un aguacero del doble lo sube 1,4 veces. Esa segunda cifra está rebajada: la lluvia satelital falla
en el aguacero de un día, y ese error le quita peso. **Con pluviómetros o radar el aguacero pesaría más.**

Queda sin explicar el 78 % de la variación. Sirve para ordenar días de más y menos peligro, no para dar un caudal.

## Cuánto aporta la evapotranspiración

Menos de lo que se esperaba. Con la evapotranspiración diaria el error baja 1,0 % [0,5; 1,5] frente a usar su promedio en cada cuenca, y 2,1 % [1,2; 3,3] frente a un solo valor para todo el país (exploratorio). La mejora viene sobre todo de **llevar la cuenta
del agua guardada**. En el trópico la evapotranspiración cambia poco de un día a otro y aquí es estimada con temperatura.

## Caudales mínimos

El error típico baja de 1,65 veces (área y lluvia media) a 1,55 con los meses secos y a 1,38 con todo el terreno. Lo último no alcanzó a confirmarse para el Q95. Para el mínimo de 7 días sí queda sobre cero (23,1 % [3,5; 36,0]), pero era un dato secundario.

## Intentos de tumbarlo (exploratorio)

| Relación | Base | Controlando altura, clima y relieve | Las 300 cuencas con esos controles |
|---|---:|---:|---:|
| Sedimentaria y caudal mínimo | −0,26 | −0,29 [−0,46; −0,13] | −0,28 |
| Bosque y respuesta | −0,51 | −0,30 [−0,47; −0,12] | −0,37 |
| Número de curva y respuesta | +0,48 | +0,25 [+0,07; +0,42] | +0,35 |

Resisten, pero **las dos últimas pierden cerca de la mitad**: parte del efecto era del lugar y no del bosque. El número de curva se calcula con la cobertura y el suelo, así que H5d y H5e no son dos evidencias separadas.
En las cuencas con menos de 34 % de bosque la respuesta mediana es 0,76, y en las de más de 51 % es 0,39.

**Esto no prueba que sembrar bosque reduzca crecientes.** Compara cuencas distintas, no la misma antes y después.

## Antecedentes

- Que el bosque regula los caudales en Colombia ya se había planteado: Poveda y Mesa sobre deforestación, y Salazar y otros en la Amazonia ([HESS 2018](https://hess.copernicus.org/articles/22/1735/2018/)). También hay un trabajo de pérdida de regulación en el Magdalena.
- No encontramos la relación entre roca sedimentaria y caudal mínimo medida en Colombia, pero las búsquedas fueron cortas y que la geología controle el caudal de estiaje es conocimiento general.

**Calificación: 2 de 5.** La regla permitía un 3 provisional para H5a. No se usa: la búsqueda de antecedentes fue corta y la idea general es conocida. Lo aportado es la comprobación ciega con muchas cuencas de Colombia.

## Qué se propone (ningún motor cambia todavía)

1. **Índice de humedad previa** para alertas: solo necesita lluvia diaria y un valor de evapotranspiración.
2. **Estimador de caudal mínimo** con área, lluvia media y meses secos, con preregistro propio de su intervalo. No reemplaza el caudal ambiental que fija la autoridad.
3. **Roca sedimentaria** como advertencia en estiaje, no como fórmula.

## Límites

Caudal medio diario; embalses y captaciones sin marcar; cobertura de una sola fecha; suelo de 100 mm igual para todas. Las cuencas de comprobación ya no sirven para probar otra hipótesis sobre estas mismas variables. No mide riesgo geotécnico.

Datos: CAMELS-COL, Jimenez y otros, [doi:10.5281/zenodo.23598410](https://doi.org/10.5281/zenodo.23598410), CC BY 4.0. No se versionan.
