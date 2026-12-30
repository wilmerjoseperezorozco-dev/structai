# El suelo húmedo antes del aguacero y los movimientos en masa en Colombia: resultados (2026-12-29)

Reglas publicadas antes de abrir los eventos: `PREREGISTRO_HUMEDAD_DESLIZAMIENTOS_2026-12.md`, commit b4774fec. El programa no cambió. Se comprobó una sola vez, con 5 011 pares municipio-día de DesInventar, 2000-2017, en la Andina y la Pacífica. Los
coeficientes venían de la UNGRD 2019-2024: otro catálogo y otros años.

## Veredicto

| | Hipótesis | Resultado [IC 95 %] | Veredicto |
|---|---|---|---|
| **H1** | A igual lluvia de 5 días, municipio y fecha, el suelo estaba más húmedo antes de los eventos | Razón 1,52 [1,40; 1,63] por cada 10 puntos de humedad | **Confirmada** |
| **H2** | Sumar la humedad baja las falsas alarmas | 2,9 puntos [1,3; 4,2] | **Confirmada** |
| **H3** | Sumar la lluvia de los 15 días anteriores baja las falsas alarmas | 2,5 puntos [1,2; 4,0] | **Confirmada** |
| **H4** | La humedad gana a la lluvia de 15 días | 0,4 puntos [−0,9; 1,3] | **No concluyente** |

Falsas alarmas al detectar el 80 % de los eventos: lluvia de 5 días 45,3 %; con humedad 42,5 %; con lluvia de 15 días 42,9 %.

**No llega a un motor.** La regla pedía una baja de 5 puntos o más, y el intervalo entero queda por debajo.

## Qué significa

- **El suelo recuerda.** La razón (1,52) salió casi igual a la explorada (1,51) con otro catálogo y otros años.
- **Pero avisar mejor es otra cosa.** Una relación firme movió poco las falsas alarmas: de 45 a 42 de cada 100 días sin evento.
- **La cuenta sencilla basta.** Si el balance de humedad gana algo a sumar la lluvia de 15 días, es del orden de un punto. Para esta pregunta no se justifica la evapotranspiración. En las crecientes de cuencas sí se justificó (`RESULTADOS_BALANCE_HIDRICO.md`).

## Comprobaciones que no cambian el veredicto

| | H2: baja con humedad | H4: humedad frente a 15 días |
|---|---|---|
| Andina (3 553 eventos) | 2,7 [0,4; 4,3] | 0,1 [−1,5; 1,4] |
| Pacífica (1 458 eventos, 4 departamentos) | 3,8 [−0,2; 6,4] | 1,1 [−0,9; 2,7] |
| Sin los días 1 y 15 | 2,5 [1,1; 4,0] | 0,4 [−0,9; 1,4] |
| Sin 2010-2011 | 2,6 [0,7; 4,2] | 0,5 [−0,8; 1,5] |
| Suelo de 50 mm | 2,3 [1,1; 3,6] | −0,2 [−1,4; 1,0] |
| Suelo de 200 mm | 3,2 [1,7; 4,8] | 0,7 [−0,3; 1,7] |

**Control falso:** con la humedad de la misma fecha un año antes, la razón es 1,05 [0,99; 1,10]. El intervalo incluye 1, pero por poco (p = 0,053 de una cola). Puede quedar un resto que no es del suelo de ese día, unas nueve veces menor que el efecto medido.

## Límites

- Son reportes por municipio, con la fecha del reporte. Un municipio poblado reporta más, y H1 lo controla comparando cada municipio consigo mismo; H2, H3 y H4 no.
- La lluvia es un promedio municipal de satélite, y el suelo es uno solo para todo el país, sin geología ni nivel freático.
- Con cuatro departamentos, el intervalo de la Pacífica es poco fiable.
- El umbral se fijó dentro de cada muestra para comparar modelos: **no es un umbral de operación**.
- El Caribe no se evaluó. Allí la lluvia previa no mejoró el aviso (#603), y eso sigue en pie.
- **No es un sistema de alerta ni predice el día o el lugar de un deslizamiento.** Tampoco dice que un lugar sea seguro.

## Qué sigue

El margen no está en afinar la lluvia: en el conjunto, ni la humedad ni la lluvia de 15 días bajan de 42 %. Son preguntas nuevas, con su propio preregistro: el terreno a escala de ladera en vez del promedio municipal, lluvia por horas e inventarios con fecha y punto exactos.
Se puede repetir con los reportes de 2025, pero no cambiaría la decisión sobre el motor salvo que la baja casi se duplicara.

Datos: CHIRPS v3 (UCSB), UNGRD (datos.gov.co), DesInventar, CAMELS-COL ([doi:10.5281/zenodo.23598410](https://doi.org/10.5281/zenodo.23598410), CC BY 4.0). Salida completa: `scripts/satelite/humedad_deslizamientos_comprobar.json`.
