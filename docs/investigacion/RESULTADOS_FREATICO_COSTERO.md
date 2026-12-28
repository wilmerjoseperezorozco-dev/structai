# Resultado: qué pasa con la capacidad portante y la licuación si sube el agua (#432)

Fecha: 2026-12-27. Reglas en el [preregistro](PREREGISTRO_FREATICO_COSTERO_2026-12.md), publicado antes de medir. Código:
`packages/motor-geotecnia/validacion/freatico_costero.py`; totales en `freatico_costero_resultados.json`, en la misma carpeta.

**Es un cálculo con motores sobre 58 sondeos de 31 sitios de otros países. No es una medición de campo ni describe el suelo del Caribe.**

## Veredictos, con el agua 0,5 m más arriba

- **H1, NO_CONCLUYENTE.** La capacidad última baja 10 % o más en el 53 % de los sondeos (IC97,5 35–72 %). El umbral era 50 %. La predicción de que pasaría no se cumplió.
- **H2, NO_CONCLUYENTE.** Deja de cumplir la capacidad portante el 33 % y empeora por licuación el 17 %. La diferencia puede ir de −44 a +6 puntos: no se puede
  decir cuál manda.

| Ascenso | Pérdida mediana de capacidad | FS portante baja de 3,0 a menos de 2,5 | Sube de clase el LPI |
|---|---|---|---|
| 0,25 m | 2 % | 0 % | 9 % |
| 0,5 m | 13 % | 33 % | 17 % |
| 1,0 m | 31 % | 84 % | 41 % |

Con 1,0 m la capacidad portante sí se afecta más que la licuación (diferencia de −64 a −15 puntos). No era la prueba principal: es descriptivo. Tampoco son daños
equivalentes: un FS de 2,4 sigue lejos de la falla, mientras que un FS a licuación menor que 1 no tiene ese margen. **45 de los 58 sondeos ya tenían algún FS a
licuación menor que 1 antes de subir el agua.**

## Lo que explica el resultado (visto después)

La pérdida depende sobre todo de **si el agua sobrepasa la base de la zapata**, y casi nada del ángulo de fricción. Zapata cuadrada de 1,5 m a 1,0 m de profundidad,
en arena, con el agua 0,5 m más arriba:

| Agua al comienzo | Pérdida de capacidad (φ de 28° a 40°) |
|---|---|
| 3,0 m o más | 0 % |
| 1,5 a 2,5 m | 4 a 5 % |
| 1,25 m | 12 a 13 % |
| 1,0 m | 21 % |
| 0,5 m | 26 a 27 % |

Bajo la base, el agua solo reduce el peso del suelo en el término de ancho. Al pasarla, reduce la sobrecarga, que en arena aporta la mayor parte de la capacidad. Es una
propiedad de la fórmula de Vesić, no un hallazgo de campo. Por eso H1 quedó al borde: mide cuántos sondeos tenían el agua cerca de 1,0 m.

**Uso práctico:** en arena costera, el dato que importa es la distancia entre la base de la zapata y el agua más alta esperada. Si el ascenso cabe en esa distancia, la
capacidad cambia poco.

## Comprobaciones

- Un segundo programa, con las fórmulas escritas aparte y sin usar los motores, dio las mismas cifras en los tres ascensos.
- Los veredictos no cambian con B = 1,0 y 2,5 m, amax = 0,25 g, Mw 6,5 y 7,5, otros pesos unitarios, la otra forma de la correlación ni un sondeo por sitio. Sin Taiwán
  quedan 17 sitios: NO_EVALUABLE.

## Límites

- 31 sitios es apenas más que el mínimo de 30; los intervalos son anchos.
- La zapata, su FS inicial de 3,0 y las clases del LPI son convenciones. Con otro margen cambian las fracciones de «deja de cumplir».
- Los tramos sin dato de finos no se evalúan, así que el aumento del LPI puede quedarse corto.
- La v2 de licuación detecta bien pero discrimina mal (especificidad 0,14 en #330).
- No incluye asentamientos, subpresión ni cambios de amax. No se citó una proyección de ascenso para el Caribe.

Faltan perfiles del Caribe colombiano (#329) para responder la pregunta original.
