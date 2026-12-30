# Teoría A, revisión: el balance de información (exploratorio, 2026-12-29)

**Es exploratorio.** Todos los datos ya se habían usado. No confirma nada, no cambia motores y **no reabre la teoría A**, que sigue archivada (P-A1 se cumplió, P-A2 falló).
Código: `scripts/hidro/balance_informacion.py`. Pruebas: `packages/eval-stats/tests/test_balance_informacion.py`.

## La pregunta

La teoría A decía que agregar una variable no mejora salvo que cumpla tres condiciones de sí o no: confiable, representativa y estimable. P-A2 falló porque la pendiente municipal,
«no representativa», mejoró igual que la de microcuenca. ¿El error estaba en la idea o en escribirla como sí o no?

## La reformulación: una cuenta

En datos nuevos, agregar *q* variables quita en promedio esta fracción del error cuadrático:

> ganancia ≈ R²ₚ − q·(1 − R²ₚ)/n

R²ₚ es el R² parcial de la variable **tal como se midió**, y *n* los casos independientes. Las tres condiciones quedan dentro:

- **Confiabilidad y representatividad** son lo mismo aquí: medir en el lugar equivocado es otra forma de medir con error. Ambas multiplican el R² parcial por un factor λ entre 0 y 1.
- **Redundancia** (la saturación de A-v2) también: si la variable nueva se parece a las que ya están, λ condicional = (λ − R²₁₂)/(1 − R²₁₂), que cae a 0.
- **Estimabilidad** es el término 1/n. Punto de equilibrio: n* = q·(1 − R²ₚ)/R²ₚ. Una variable que explica el 5 % necesita 19 casos independientes.

**No es nueva.** Es la forma por caso de la condición de Wu, Harris y McAuley (2007), que Shmueli (2010) usa para explicar por qué un modelo incompleto puede predecir mejor.
Lo leído es Shmueli; del artículo de 2007 solo se vio el resumen.

## Qué se midió (caudal máximo de 10 años, 470 estaciones de área revisada)

**1. La fórmula sigue la dosis de error.** Se ensució la lluvia a propósito y se comparó con validación ciega por zonas:

| Confiabilidad | 1,0 | 0,9 | 0,7 | 0,5 | 0,3 | 0,1 | 0 |
|---|---|---|---|---|---|---|---|
| Ganancia observada | 28,9 % | 25,8 % | 19,9 % | 13,9 % | 7,9 % | 2,4 % | −0,2 % |
| Fórmula | 29,1 % | 26,0 % | 20,2 % | 14,4 % | 8,3 % | 2,7 % | 0,0 % |

Pesa poco: el R² parcial sale de las mismas estaciones. Una variable a medias confiable **sigue ayudando**; no hay un umbral de sí o no. Eso es coherente con lo que hizo fallar P-A2.

**2. Agregar una variable inútil casi no cuesta cuando hay muchos casos.** Ruido puro, ganancia media en zonas no vistas: −17,8 % con 10 casos, −5,1 % con 25, −2,2 % con 50 y −1,0 % con 100.

**3. Con pocos casos, los propios datos no saben decidir.** Con 10 a 25 casos ninguna regla estadística (F > 1, 2, 3,84 o 10) le ganó a «agregar siempre» cuando la variable era buena,
ni a «no agregar» cuando era ruido. Ahí es donde sirve saber **de antemano** qué tan confiable es la variable. Con 100 casos la decisión casi no importa.

## Qué se cae

- **El caudal regional deja de apoyar la teoría A.** `DVT-REG-B0` figuraba como «agregar no mejora». En las mismas 257 cuencas, la lluvia sobre el área daba −0,083 [−0,184; +0,016]:
  una mejora no detectada, no una ausencia de mejora. Con 470 estaciones M1 sí supera a B0. Es la **explicación rival 1, baja potencia**.
- **Corregir el área no fue la causa.** En 202 estaciones comunes, la lluvia aporta −0,068 con el área vieja y −0,051 con la corregida; cambio +0,017 [−0,010; +0,051].
- **La condición 3 no explica las pérdidas con miles de casos.** `DVT-H2-ED-ONI` empeoró de forma significativa con 3.189 eventos de calibración, donde estimar dos parámetros cuesta
  menos de 0,1 %. La causa es otra y no está identificada: puede ser la forma de calibrar o que la relación cambie entre periodos.

## Qué no se pudo sostener

Se buscó una cuarta condición, que la relación sea **estable** entre donde se ajusta y donde se usa. No quedó apoyada: al predecir cada región sin haberla visto, la lluvia ayudó en las cuatro
(Andina 25 %, Caribe 25 %, Pacífica 45 %, Orinoquia 27 %). En la Orinoquia el exponente propio sale −0,71, pero con intervalo [−1,64; +0,54] y 32 estaciones: no demuestra un cambio de signo.
Queda como hipótesis.

## Cómo usarla en StructAI (propuesta, sin aplicar)

1. Antes de agregar una capa, escribir R²ₚ esperado, λ y n, y calcular la ganancia. Si n es menor que n*, no agregarla.
2. Reemplazar «no mejora» por tres salidas: **no aporta** (el intervalo descarta la ganancia útil), **no se sabe** y **empeora**.
3. Comparar siempre dos inversiones: otra capa, o medir mejor la que ya está. Pasar de λ₁ a λ₂ vale R²ₚ(verdadero)·(λ₂ − λ₁).

## Predicciones para una prueba con datos no vistos (borrador, no preregistrado)

- **P1.** En cuencas de otro país, la ganancia de agregar lluvia al área calculada por la fórmula con una mitad del país cae a ±5 puntos de la observada en la otra mitad, para n de 15, 25, 50 y 100.
- **P2.** Con n ≤ 25, elegir variables por una confiabilidad fijada antes, con una fuente independiente, da menos error que elegirlas con la prueba F.
- **P3, la que puede refutarla.** Si con n ≥ 200 alguna variable empeora de forma significativa, la fórmula está incompleta y falta la condición de estabilidad.

P1 sola no aporta mucho, porque es estadística conocida. **Lo que podría ser propio es P2** y la revisión sistemática de los resultados negativos ya publicados.

## Límites

Una sola variable principal, un país, relación lineal en logaritmos y error de medición simulado como ruido independiente. El error real suele tener sesgo y forma espacial. *n* son casos
independientes: con estaciones vecinas el número efectivo es menor que el de filas. Las clasificaciones medidas con AUC no siguen esta fórmula de forma directa.

## Fuentes

- Wu, Harris y McAuley (2007), [The use of simplified or misspecified models: linear case](https://doi.org/10.1002/cjce.5450850401) (solo resumen).
- Shmueli (2010), [To explain or to predict?](https://arxiv.org/abs/1101.0891)
- Luijken y otros (2019), [Impact of predictor measurement heterogeneity](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6619392/) (resumen y fragmentos).
