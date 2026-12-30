# Resultados: confiabilidad intermedia y cambio de signo, en Brasil y Estados Unidos (2026-12-29)

Preregistro: [`PREREGISTRO_CONFIABILIDAD_BRASIL_2026-12.md`](PREREGISTRO_CONFIABILIDAD_BRASIL_2026-12.md), subido en el commit `61c37ebd` antes de descargar caudales. Una corrida por país, sin cambiar programas ni criterios.

**En una frase:** la cuenta que predice la ganancia volvió a acertar, pero la regla para decidir con ella **no se sostuvo**, y la del cambio de signo queda descartada.

## Veredictos

| Hipótesis | Brasil (585 cuencas) | Estados Unidos (527) |
|---|---|---|
| **H1.** La cuenta acierta la ganancia | **Confirmada**: desvío de 4,3 a 4,9 puntos | **Confirmada**: 1,8 a 2,3 |
| **H2.** La regla nunca pierde más de 1 punto y gana a las usuales | No confirmada | No confirmada |
| **H3.** El R² se pronostica sin caudales (±0,10) | **No**: pronóstico 0,08, real 0,25 | **Sí**: pronóstico 0,26, real 0,16 |
| **H4.** La lluvia lejana daña más que la barajada | No confirmada: +2,5 [−1,5; +5,4] | No confirmada: +1,4 [−1,2; +3,5] |
| **H5.** Sacar lo que cambia de signo mejora | **No: empeora** 2,6 puntos [0,3; 4,1] con n = 100 | No confirmada: +0,3 [−0,4; +0,9] |

Error cuadrático quitado frente al modelo de solo área:

| | n | Siempre | F > 3,84 | Cresta | λ ≥ 0,7 | **Previa** |
|---|---|---|---|---|---|---|
| Brasil | 25 | 5,1 % | 2,5 % | 5,1 % | 3,2 % | **4,0 %** |
| Brasil | 50 | 8,0 % | 6,7 % | 7,8 % | 4,1 % | **6,5 %** |
| Estados Unidos | 25 | −0,3 % | −0,6 % | 0,9 % | 1,3 % | **2,0 %** |
| Estados Unidos | 50 | 2,4 % | 1,5 % | 2,5 % | 1,7 % | **3,1 %** |

## Discusión

**1. Lo que sí queda en pie.** La cuenta entre lo que explica la variable, su confiabilidad y el número de casos acertó en tres países y 44 versiones de la lluvia, con 2 a 6 puntos de desvío. Es estadística conocida, comprobada
aquí con caudales reales. El R² de referencia sale de las mismas cuencas, así que mide si la forma es correcta, no si se puede pronosticar todo desde cero.

**2. En Estados Unidos la regla fue la mejor con 25 y 50 casos, pero el criterio era más exigente.** Con n = 25 les ganó a «siempre» (−2,2 [−3,8; −1,1]), a las reglas F y a la cresta. Falló porque el intervalo frente a «no agregar nada»
llega a +3,1. Hay indicio, no confirmación.

**3. En Brasil la regla perdió por una razón de fondo.** Pronosticó que la lluvia explicaría poco y explicó el triple. El exponente fue 2,0, y en Colombia 1,0: **la relación no se transporta de un país a otro**.

**4. Una confiabilidad baja no quiere decir variable inútil.** La lluvia de 30 días (7 de julio a 5 de agosto de 1996) tenía λ = 0,10 y quitó 20,1 % del error con n = 100, tanto como la media de 40 años. λ medía
qué tan bien representa la **lluvia media anual**. Pero esa ventana mide otra cosa que importa más para las crecientes. Este es el error de fondo de la teoría A: la confiabilidad se debe medir contra **lo que gobierna el fenómeno**, no contra la variable de siempre.

**5. El cambio de signo no sirve como alarma.** Marcaba también variables buenas: en Brasil señaló el 58 a 61 % de las veces dos ventanas de 90 días que ayudaban 13 a 16 %. El daño de la lluvia lejana visto en Chile no se repitió
en ninguno de los dos países. Era propio de Chile, o casualidad.

## La pista nueva (exploratoria)

Del punto 4 salió una pregunta: ¿qué lluvia explica mejor la creciente? Programa: `scripts/hidro/lluvia_clave.py`. Error quitado en zonas no vistas:

| Lluvia | Brasil | Chile |
|---|---|---|
| Media anual (la que usa hoy nuestro estudio de Colombia) | 20,6 % | 65,5 % |
| **Máximo diario de cada año, promediado** | **36,6 %** | **72,6 %** |
| Mejor mes de los doce | 40,6 % (septiembre) | 72,2 % (mayo) |

La diferencia entre el máximo diario y la media es de −16 puntos [−28; −4] en Brasil y −7 [−14; −2] en Chile. Se vio después de abrir los datos y el mejor mes se escogió entre doce: **no está confirmado**. Tampoco es una idea nueva: el
diseño de drenaje ya usa lluvias intensas, y [Chagas y otros (2022)](https://doi.org/10.1029/2021GL096754) mostraron que las crecientes de Brasil siguen la humedad del suelo. Lo útil es probarlo en Colombia.

## Calificación: 2 de 5

El criterio para un 3 exigía H1 y H3 en los dos países y H2 en Estados Unidos. No se cumplió. **La teoría A deja de ser candidata a 3 como regla de decisión.**
Lo aprovechable es la cuenta, el resultado negativo bien documentado en tres países y la pista de la lluvia máxima.

## Consecuencias

- La regla «decidir por confiabilidad fijada antes» y la alarma de cambio de signo **no se llevan a los motores**.
- Siguiente prueba propuesta: en Colombia, comparar área + lluvia media contra área + lluvia máxima diaria, con preregistro. Si mejora, alimenta el caudal regional de AquAI.

## Desviaciones y límites

- Los picos de Estados Unidos se bajaron por la API nueva del USGS (`eeuu_bajar_picos.py`), porque la vía escrita en el programa era demasiado lenta. Se compararon 8.008 picos con 97 archivos de la vía vieja: los que tienen la
  misma fecha coinciden en valor; en unos 300 la fecha corre un día, por la hora universal.
- Brasil usa caudal medio diario y Estados Unidos pico instantáneo. La λ de Daymet es un supuesto. Los productos de lluvia comparten estaciones, así que sus λ pueden estar altas.
- Hay cuencas anidadas. H2 tenía poca potencia en Brasil (1 a 2 de 7 en simulación).

Datos: [CAMELS-BR 1.2](https://doi.org/10.5281/zenodo.15025488) y [CAMELS 1.2](https://doi.org/10.5281/zenodo.15529996), CC BY 4.0; picos del USGS, dominio público. No se versionan.
