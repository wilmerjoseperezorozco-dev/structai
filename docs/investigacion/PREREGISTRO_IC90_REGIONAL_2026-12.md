# Preregistro: ¿el intervalo del 90 % de las crecientes se cumple en cada región? (#1566)

Escrito y subido el 2026-12-27, **antes** de calcular la cobertura por región del modelo B0. El código que lo ejecuta
(`scripts/hidro/ic90_regional.py`) entra en el mismo commit y hasta aquí solo se probó con datos inventados.

## Pregunta

El motor `caudal_regional` estima Q_T = q_T · A con un caudal específico nacional y entrega un intervalo del 90 % sacado
de los residuos de todo el país. ¿Ese intervalo contiene 9 de cada 10 crecientes en cada región, o solo en el promedio?

## Lo que ya se sabe (y le quita mérito a la predicción)

- Cobertura nacional de B0, corregida en #855: 87,5 / 87,2 / 87,9 / 87,5 / 87,5 % para T = 2, 5, 10, 25 y 50 años.
- Cobertura por región de **otros** modelos a 10 años. Caribe: 71,2 % (B1) y 74,6 % (M2). Andina: 87,5 y 93,4 %.
  Pacífica: 94,3 y 88,6 %. Orinoquía: 100 y 81,8 %.
- Por eso la parte 1 es casi una confirmación, no un descubrimiento. La cobertura por región de B0 no se ha calculado.

## Datos

Los del estudio #151, sin cambios: 257 estaciones del IDEAM con 30 años o más y representatividad ≤ 0,10, variante r1500, en
50 bloques de 1° × 1°. Por región: Andina 152, Caribe 59, Pacífica 35, Orinoquía 11. Amazonía no tiene.

**Validación ciega.** Cada estación se predice sin ella, sin las que están a menos de 50 km y sin las de su misma corriente.

## Intervalos que se comparan

El valor central es siempre el del motor (mediana nacional de Q/A en las estaciones de entrenamiento). Solo cambia el intervalo.

| Clave | Residuos que usa | Regla |
|---|---|---|
| N | todo el país | percentiles 5 y 95, como el motor de hoy |
| R | solo la región de la estación | cuantiles conformes, que corrigen por el número de datos |
| C | la región con peso 1 y el resto del país con un peso total de 30 estaciones | los mismos cuantiles conformes, ponderados |

El peso de 30 se fija ahora y no se ajusta. Si R o C no alcanzan a estimar el cuantil (menos de 19 residuos efectivos), se usa N y
se cuenta cuántas veces pasó.

## Hipótesis

- **H1 (primaria).** A 10 años, la cobertura de N en el Caribe es menor que 80 %. *Predicción: se cumple.*
  Se informa también el IC 95 % por bloques. Si su límite superior llega a 90 % o más, se declara «compatible con el nominal» aunque
  el valor central esté por debajo de 80 %, y H1 queda NO CONCLUYENTE.
- **H2.** A 10 años, C cubre al menos 85 % en Andina, Caribe y Pacífica. *Predicción: se cumple.*
- **H3.** C es más angosto que R. *Predicción: se cumple en el Caribe y la Pacífica; en la Andina serán casi iguales.*

## Criterio de decisión

Un intervalo es **admisible** si cubre al menos 85 % a 10 años en las tres regiones con 30 estaciones o más, y no baja de 80 % en
ninguna de ellas para ningún periodo de retorno. Entre los admisibles gana el de menor ancho a 10 años: la mediana
de ln(límite superior / límite inferior) de cada región, promediada entre las tres.

Si ninguno es admisible, la recomendación es que el motor no entregue intervalo en las regiones que fallan.

Orinoquía se informa pero no decide: con 11 estaciones no se puede concluir.

## Control del instrumento

Antes de leer nada por región, la cobertura nacional de N debe reproducir las cinco cifras ya publicadas en
`FE_DE_ERRATAS_855.md`. Si no coinciden, el cálculo se detiene.

## Límites declarados

- Con 35 estaciones en la Pacífica, un intervalo que cubra de verdad el 90 % puede dar menos de 85 % por azar cerca de una de cada
  cuatro veces. El criterio puede descartar un método bueno.
- El Caribe tiene pocos bloques: el IC por bloques sale con advertencia de poco fiable por debajo de 30.
- Las mismas estaciones sirven para elegir y para medir. La cobertura del ganador puede salir algo optimista.
- Q_T es el ajuste GEV de cada estación, no la creciente verdadera: el intervalo no incluye el error de ese ajuste.

## Exploratorio (se rotula así)

Peso del resto del país en 15 y 60; por qué lado falla el intervalo; error típico y sesgo del valor central por región.

## Qué cambia en el producto

Nada todavía. `caudal_regional.py` está atado por huella a su paquete de evidencia: cualquier cambio entra en la versión 1.1.0,
con revisión humana (#1562).
