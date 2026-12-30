# Resultados: arcillas de Brasil y Venezuela frente al resto del mundo (2026-12-29)

Reglas publicadas antes en [PREREGISTRO_ARCILLAS_SURAMERICA_2026-12.md](PREREGISTRO_ARCILLAS_SURAMERICA_2026-12.md). Se midió una vez, con el programa congelado. Cifras: `packages/motor-geotecnia/validacion/arcillas_suramerica_resultados.json`.

**En una frase:** la hipótesis principal pasa su regla, pero depende de datos sin origen y **no se usa** como un hecho sobre los suelos de Brasil.

| | Resultado | Veredicto |
|---|---|---|
| **H1** El Cc de Brasil se aparta del mundo | **1,31 veces**, p = 0,033, 8 zonas | **CONFIRMADA** por la regla; ver abajo |
| **H2** La banda mundial sirve en Brasil | cubre 78,8 % (se pedía 80 %), p = 0,15 | **NO CONCLUYENTE** |
| **H3** La resistencia de Brasil y Venezuela se aparta | 0,93 veces, p = 0,54, 7 zonas | **NO CONCLUYENTE** |

De las tres predicciones publicadas acertó una (H3). Se esperaba H1 no concluyente y H2 aprobada por poco.

## Por qué H1 no se usa

| Zona de Brasil | Muestras | Cc frente al mundo | ¿Dice de qué estudio viene? |
|---|---:|---:|---|
| Río de Janeiro | 79 | 2,36 | solo 6 |
| Santos | 66 | 2,17 | no |
| São Paulo | 28 | 1,75 | no |
| Recife | 13 | 1,34 | sí |
| Minas Gerais | 5 | 1,28 | no |
| Ouro Preto | 7 | 1,16 | sí |
| Brasilia | 10 | 0,88 | sí |
| Jacarepaguá | 45 | 0,84 | sí |

1. **La diferencia está en las filas sin origen.** Con las de origen conocido, el análisis que ya estaba anunciado da **0,88 veces** (p = 0,31, 5 zonas): cambia de lado.
2. **Río se contradice a sí mismo:** 2,38 veces en 73 muestras sin origen y 0,68 en 6 con origen.
3. **Son puntos leídos de una gráfica impresa.** Entre 77 y 100 % de esas filas caen en una rejilla de 1/236 en la relación de vacíos; en el resto del mundo, 5 %. Leer de una gráfica no invalida un dato, pero sin la fuente no se puede comprobar qué ejes, qué suelo ni qué definición de Cc tenía.

La segunda y la tercera se miraron **después** de ver el resultado. Por eso no cambian el veredicto: explican por qué no se construye nada sobre él. También se revisó si esos Cc eran imposibles frente a los vacíos, y **no lo son** (3 a 7 % superan e0; en el mundo, 11 %).

Lo que lo resolvería: identificar la fuente de esas 172 filas, o muestras nuevas con ficha. El artículo de Cozzolino (1961) sobre arcillas brasileñas es un candidato; no se pudo consultar.

## ¿Es especial Sudamérica?

No hay base para decirlo. En compresibilidad, 1 de 4 países de control se aparta tanto o más; en resistencia, 5 de 8. H1 y H2 son solo de Brasil.

## Lo que se describe, sin veredicto

| | Zonas | Razón | p |
|---|---:|---:|---:|
| Cc, origen conocido | 5 | 0,88 | 0,31 |
| Cc, e0 de 1 o más | 6 | 1,26 | 0,07 |
| Cc, sin residuales ni Brasilia | 5 | 1,75 | 0,010 |
| Resistencia, solo veleta | 3 | 0,83 | 0,26 |
| Resistencia, sin residuales | 6 | 0,88 | 0,30 |

La zona más baja en resistencia es Sucre, en el mar Caribe venezolano: 0,55 veces, con 7 muestras. Es una zona; no permite concluir.

## Qué queda para StructAI

- **Ningún motor cambia.** Siguen pidiendo Cc y resistencia al usuario.
- **Sirve lo que mostró el resto del mundo:** Cc = 0,40 (e0 − 0,25) se queda corta en arcillas muy blandas. Con e0 mayor que 2,5 lo medido es 1,65 veces lo calculado, y 9 de cada 10 muestras caen entre 0,86 y 3,97 veces. Usarla ahí subestima el asentamiento. Es descriptivo: se calculó antes de fijar las reglas y no se ha probado con datos aparte.
  - **Corrección del 2026-12-29:** ese 1,65 está bien calculado, pero las reglas decían «en todas partes» y no es así. 28 de las 46 zonas con muestras tan blandas son de Finlandia y Canadá, de arcillas muy sensibles. Contando solo las zonas con 3 muestras o más de esa clase, y cada zona igual: Canadá 3,28 veces (8 zonas), Finlandia 1,91 (14) y las demás **1,37** (13; en 12 la fórmula se queda corta).
  - **Ya se probó con datos aparte y no se sostiene como frase general:** en Países Bajos es 1,11 veces. Ver [RESULTADOS_ARCILLAS_MUY_BLANDAS.md](RESULTADOS_ARCILLAS_MUY_BLANDAS.md).
- **Colombia sigue sin medirse:** 5 muestras de Medellín, sin relación de vacíos.
- Estas 15 zonas ya se vieron: no sirven para confirmar otra fórmula ni otro corte.

## Comprobación

Un segundo programa, con otra manera de calcular las medianas, da las mismas 8 zonas y la misma razón (1,3116). Pruebas en `packages/motor-geotecnia/tests/test_arcillas_suramerica.py`; revisión de las filas en `arcillas_suramerica_calidad.py`.
