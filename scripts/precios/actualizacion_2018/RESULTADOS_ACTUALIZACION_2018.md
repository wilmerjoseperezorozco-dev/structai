# Actualizar los precios de 2018 sin tocar la base: resultados (2026-12-27)

Criterio fijado antes en `PREREGISTRO_ACTUALIZACION_2018.md`. Se reproduce con `evaluar.py CARPETA_PARQUET`; los precios no se versionan.

## Índice oficial, dic-2018 a oct-2026
Total 1,56; materiales 1,47; mano de obra 1,73; equipo 1,42. El 1,82 del catálogo no es la variación del ICCV: su origen no está documentado.

## Error frente a precios reales de 2026
| Factor | Error típico en B (19 parejas) | Sesgo en B | Error típico en A (64) |
|---|---|---|---|
| F0, dejar el de 2018 | 0,626 | 1,87 | 0,977 |
| F1, 1,82 | 0,156 | 1,03 | 0,378 |
| F2, DANE total | 0,214 | 1,20 | 0,530 |
| F3, DANE por insumo | 0,273 | 1,27 | 0,580 |
| F4, DANE por insumo × 1,273 | 0,168 | 1,02 | 0,339 |

- F1 y F4 quedan a menos de 0,02. Por la regla 1 se usa F4; por la regla 2, **1,82 no queda descartado**. F4 gana en el 64 % de los remuestreos por familia.
- Rango del 80 % de F4: multiplicar o dividir por 1,48. Cubre 16 de 19 en B; fuera quedan cemento, soldadura 6013 y desencofrante.
- En A, compras del Estado, el rango cubre 36 de 64 y los 64 precios superan el índice oficial. Por eso tubería, accesorios y acabados no se dan por comprobados.

## Decisión
El precio guardado no cambia. Al mostrarlo, el chat dice que es de 2018 y añade una estimación:
con rango en las familias comprobadas, y solo el alza oficial, avisando que suele quedarse corta, en lo demás. Cemento, soldadura 6013 y desencofrante no llevan estimación: ahí el índice falló.

## Lectura de respuestas reales del chat (5 preguntas)
En 3 apareció el precio de 2018 con su estimación. El cemento mostraba unos 330 COP/kg, muy por debajo del mercado; por eso se quitó.
En 2 (concreto de 3000 psi por m³ y repisa) la búsqueda no encontró el precio guardado: es un fallo anterior y sigue abierto.

## Enmienda 1
La mezcladora de 2018 es por día y la de INVIAS por hora; la pareja dividía por 8 en vez de multiplicar (cociente 0,03 en vez de 1,77).
Se corrigió después de ver el resultado. Con el error, F4 daba 0,177 y F1 0,234; sin él, 0,168 y 0,156. El ganador es el mismo, pero 1,82 pasó de descartado a empatado.

## Límites
Exploratorio: 12 de las 19 parejas de B ya se habían visto. No consta el mes ni el IVA de los precios de 2018. Hace falta una muestra nueva de precios
de Barranquilla para confirmarlo.
