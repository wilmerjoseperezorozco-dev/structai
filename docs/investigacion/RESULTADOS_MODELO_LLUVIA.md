# El modelo de área y lluvia estima mejor las crecientes; su intervalo todavía no se puede publicar (#1568)

Preregistro: [`PREREGISTRO_MODELO_LLUVIA_2026-12.md`](PREREGISTRO_MODELO_LLUVIA_2026-12.md) (commit 3b77a45c, con los números congelados y subido antes de
bajar las crecientes nuevas). Las atribuciones de HydroSHEDS y CAMELS-COL están en [`PREREGISTRO_CUENCAS_NACIONALES_2026-12.md`](PREREGISTRO_CUENCAS_NACIONALES_2026-12.md).

## Resumen

- **H1 se cumple:** sumar la lluvia reduce el error. Es la nueva línea base simple, por encima del caudal específico constante (B0).
- **H2 no se cumple:** el intervalo cubre 85,3 % de las estaciones nuevas, pero en la Andina cubre 78,3 % y se exigía 80 %.
- **El motor no cambia.** Es la fila «sí / no» de la tabla de decisión: línea base nueva, intervalo sin publicar.

## Resultado preregistrado (T = 10 años)

| | Criterio | Resultado | Veredicto |
|---|---|---|---|
| **H1** | IC 95 % de la diferencia de error por debajo de 0 en las 236, y media negativa en las 95 nuevas | −0,205 [−0,290; −0,121]; nuevas −0,124 | **CONFIRMADA** |
| **H2** | intervalo entre 85 y 97 % en las nuevas, y ≥ 80 % por región con n ≥ 30 | 85,3 % (81 de 95); Andina 78,3 % (36 de 46) | **NO CONFIRMADA** |

Las dos predicciones acertaron. A H2 le faltó una estación andina: con 37 de 46 habría pasado. No se mueve el criterio.

**Control:** las 10 estaciones conocidas se reprodujeron sin diferencia.

## Qué tan sólida es H1

- **En las 95 nuevas solas la mejora no es concluyente:** −0,124 [−0,271; +0,021]. El criterio solo pedía signo negativo, porque se sabía que serían pocas.
- La mayor parte de la evidencia viene de las 141 aparte: −0,260 [−0,360; −0,153]. Con ellas ya se había medido B0, aunque no M1.
- La dirección es la misma en los cinco periodos de retorno y en los dos grupos.

| T (años) | Diferencia, 236 estaciones | Error típico B0 → M1 | Cobertura B0 / M1 | Diferencia, 95 nuevas |
|---:|---|---|---|---|
| 2 | −0,189 [−0,265; −0,118] | 1,80 → 1,51 | 85,2 / 89,8 % | −0,161 [−0,270; −0,057] |
| 5 | −0,206 [−0,286; −0,127] | 1,87 → 1,57 | 84,3 / 91,1 % | −0,139 [−0,272; −0,012] |
| 10 | −0,205 [−0,290; −0,121] | 1,95 → 1,55 | 85,2 / 89,8 % | −0,124 [−0,271; +0,021] |
| 25 | −0,217 [−0,312; −0,124] | 2,05 → 1,65 | 85,2 / 88,1 % | −0,127 [−0,298; +0,038] |
| 50 | −0,238 [−0,338; −0,139] | 2,11 → 1,71 | 85,6 / 85,6 % | −0,135 [−0,320; +0,045] |

Solo T = 10 decide. El intervalo de M1 es además más angosto: entre sus límites hay 10,5 veces, y en B0 hay 21,6.

## La falla del intervalo: falta agua, no años de datos

Exploratorio y posterior al resultado; **no cambia el veredicto** (`causa_falla_intervalo.py`).

**El ruido de los registros cortos no la explica.** Fue la primera sospecha, porque con 20 años o más el intervalo cubre 90,3 % de las andinas. Pero simulando
series del mismo largo, ese ruido es solo el 5 % del error. Un intervalo que lo sume no recupera ninguna estación.

**La pista fuerte es el agua que falta.** De las 10 fallas andinas, 8 tienen crecientes muy por debajo de lo estimado. En esas 8 sale por el río menos del 20 %
de la lluvia; en las 36 que acertaron, ninguna baja de ahí. En cuencas con el área bien medida lo normal es 58 %. Hay dos explicaciones posibles, sin separar:

- el área está inflada, por ajuste a un río más grande;
- el agua se capta o se desvía antes de la estación. Tres de las ocho tienen el área de CAMELS-COL, así que el área sola no lo explica todo.

La prueba de balance de #1566 solo miraba el exceso de agua, no la falta. La función nueva `falta_agua` cubre ese lado: contra 337 áreas de CAMELS-COL detecta 7
de 18 áreas infladas, con 4 falsas alarmas en 305 buenas. No se usa todavía para excluir nada. Con ese umbral quedarían marcadas 8 estaciones de calibración,
1 aparte y 6 nuevas.

**Cuidado con la circularidad.** Un río al que le falta agua también tiene crecientes menores. Quitar esas estaciones sube la cobertura casi por construcción.
Solo es legítimo si una revisión independiente muestra área equivocada o captación, y el intervalo diría entonces «no vale en ríos con captaciones».

## Estaciones

De 280 nuevas con cuenca utilizable quedaron 95: 137 tenían menos de 15 años, 47 más de 10 % de valores repetidos y 1 estaba fuera del dominio. De las 144
aparte quedaron 141 dentro del dominio.

## Qué sigue

- En esta fuente ya no quedan estaciones sin usar con cuenca utilizable y registro suficiente. Otra prueba del intervalo necesita años nuevos, otra fuente u otro país.
- Las 15 estaciones a las que les falta agua ya se revisaron: en 9 el área es de otro río ([revisión](REVISION_ESTACIONES_SIN_AGUA.md)). La revisión de
  [todas las estaciones en uso](REVISION_RED_ESTACIONES.md) ya está hecha, y el
  [reajuste con las 470](RESULTADOS_REAJUSTE_470.md) pasa la validación por zonas.
- #1562 sigue sin constantes que revisar.

## Límites

Máximo horario, no pico instantáneo. Lluvia media anual, no la de la tormenta. No se probó causalidad. No sustituye el estudio hidrológico de un proyecto.

Datos: `scripts/hidro/cuencas_sin_usar.csv`, `modelo_lluvia_congelado.json`, `modelo_lluvia_resultados.json`, `causa_falla_intervalo_resultados.json`.
