# Resultados: la confiabilidad fijada antes, probada en Chile (2026-12-29)

Preregistro: [`PREREGISTRO_CONFIABILIDAD_CHILE_2026-12.md`](PREREGISTRO_CONFIABILIDAD_CHILE_2026-12.md), subido en el commit `65b09ee7` antes de descargar los caudales. Una sola corrida, sin cambiar criterios.
Programa: `scripts/hidro/chile_confiabilidad.py`. Quedaron **158 cuencas en 24 fajas**: 44 salieron por tener menos de 15 años y 5 por un ajuste GEV inválido.

## Resultado

| Hipótesis | Veredicto | Lo medido |
|---|---|---|
| **H1.** La cuenta acierta la ganancia | **Confirmada** | Desvío medio de 6,3, 5,9, 5,9 y 5,0 puntos con n = 15, 25, 50 y 75; suponer la misma ganancia para todas falla por 28 a 30 |
| **H2.** La confiabilidad fijada antes decide mejor | **Confirmada** | Las 14 comparaciones quedan por debajo de 0 |
| **H3.** Agregar es barato con muchos casos | **No confirmada** | Con n = 75, la lluvia tomada a 1.000 km empeora 11,2 % [6,4; 16,4] |

**Error cuadrático quitado frente al modelo de solo área** (promedio de las 14 versiones de la lluvia):

| n | Nunca | Siempre | F > 1 | F > 2 | F > 3,84 | Cresta | Placebo | **Previa** |
|---|---|---|---|---|---|---|---|---|
| 15 | 0 | 34,2 % | 34,5 % | 34,8 % | 34,7 % | 35,0 % | 22,0 % | **37,0 %** |
| 25 | 0 | 39,3 % | 39,5 % | 39,7 % | 40,0 % | 39,7 % | 28,0 % | **42,7 %** |
| 50 | 0 | 40,6 % | 40,7 % | 40,8 % | 41,1 % | 41,0 % | 29,0 % | **43,4 %** |
| 75 | 0 | 41,4 % | 41,5 % | 41,6 % | 41,9 % | 41,9 % | 29,6 % | **43,2 %** |

Frente a la mejor rival, la ventaja es de **2,0 puntos con n = 15** [0,8; 3,3] y **2,7 con n = 25** [1,8; 4,0]. Es consistente, pero **pequeña**.

## Discusión: qué significa y qué no

**1. La lluvia pesa mucho más en Chile de lo que supusimos.** El R² parcial es 0,72, frente al 0,16 de Colombia que usó la regla. Chile va del desierto al bosque lluvioso. Eso dio más potencia de la esperada.

**2. La ventaja sale de descartar lo inútil, no de afinar la cuenta** (exploratorio). Entre las 14 versiones no había ninguna con λ entre 0,04 y 0,50. Por eso cualquier umbral en ese tramo habría dado casi el mismo resultado:
la prueba **no** valida el umbral exacto. Al dejar solo las 10 versiones útiles la regla **pierde** 3,3 puntos con n = 15, porque descarta la lluvia de 300 km, que ayudaba 31,5 %; con 25 o más empata.

**3. La regla quedó demasiado estricta.** Con el R² de Colombia pide λ ≥ 0,51 con 15 casos. Con el de Chile bastaba 0,12. Agregando error a propósito, una lluvia con λ = 0,3 todavía ayudaba 12 % (error suelto) y
7 % (error parecido entre vecinos). La parte frágil es suponer de antemano cuánto explica la variable, no su confiabilidad.

**4. Lo más interesante es la falla de H3.** Con n = 75 el ruido barajado cuesta 1,5 a 2,1 %, como dice la cuenta (1,4 %). La lluvia de otro lugar cuesta 11 %. La diferencia es que esa lluvia es real y tiene forma en el mapa:
en el norte se relaciona con la creciente a favor (+0,57) y en el sur al revés (−0,27). El ajuste aprende una relación que no vale en las zonas reservadas. Con campos inventados parecidos entre vecinos el daño
medio fue menor (3,9 %), así que la sola semejanza entre vecinos no lo explica todo. **Apunta a que a la cuenta le falta la condición de estabilidad**, la que en Colombia no se pudo sostener. Se vio después de la prueba:
es una hipótesis nueva, no un resultado.

## Antecedentes

- Que las variables con forma espacial engañan a los modelos ya está publicado: [Meyer y otros (2019)](https://doi.org/10.1016/j.ecolmodel.2019.108815).
- Que con pocos datos conviene fijar las variables por conocimiento externo también es una recomendación conocida en estadística clínica (Steyerberg y otros).
- La cuenta base es de Wu, Harris y McAuley (2007).
- **No encontramos** una regla que use la confiabilidad medida por colocación triple, sin mirar la respuesta, para decidir si una variable entra a una regresión regional de crecientes. Fueron siete búsquedas y se leyeron sobre
  todo resúmenes: no es una revisión completa.

## Calificación: 2 de 5, candidata a 3

El preregistro ponía como condición necesaria para un 3 que H1 y H2 se confirmaran y que no apareciera un antecedente. Se cumplió, pero **no se le da el 3**, por tres razones: la ventaja es de 2 a 3 puntos, depende de una mezcla que
escogimos nosotros y el umbral no quedó probado. Para llegar a 3 falta:

1. Repetirla en **otro país**, con versiones de confiabilidad intermedia (0,1 a 0,5) y un preregistro nuevo.
2. Probar la condición de estabilidad: medir en las estaciones de ajuste si la relación cambia de signo entre zonas, y ver si eso predice qué variables hacen daño.
3. Una revisión de antecedentes completa y la lectura de una persona hidróloga o estadística.

## Qué cambia en StructAI

Nada en los motores. Como criterio de trabajo: antes de agregar una capa, medir su confiabilidad con fuentes independientes, descartar la que esté cerca de 0 y revisar que la relación tenga el mismo signo en todas las zonas.

## Límites

Caudal medio diario, no pico instantáneo. Cuencas con poca nieve e intervención. La λ de CR2MET sale de productos que comparten estaciones, así que puede estar alta. Las particiones se superponen; los intervalos
remuestrean fajas, no particiones. Hay cuencas anidadas; la distancia de 50 km no las separa del todo.

Datos: Alvarez-Garreton y otros (2018), [CAMELS-CL](https://doi.org/10.1594/PANGAEA.894885), CC BY 4.0. SHA-256 del archivo de caudales: `7f74cf1a…1760`.
