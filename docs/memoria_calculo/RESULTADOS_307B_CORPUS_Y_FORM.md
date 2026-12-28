# Resultados: edificios al día y confiabilidad con FORM corregido (F3b-2)

Fecha: 2026-12-27. Ciclo DVT, issue #307. Preregistro: [PREREGISTRO_307B_CORPUS_Y_FORM.md](PREREGISTRO_307B_CORPUS_Y_FORM.md) (commit ee4ac80c, no ciega). **β es informativo: no
cambia factores de la NSR-10 ni aprueba diseños (#18).**

## Veredicto

Las tres puertas de calidad pasan, así que las hipótesis se evalúan.

| Hipótesis | Noviembre | Ahora |
|---|---|---|
| H-F3a: mediana de β ≥ 3,8 | CONFIRMADA | **CONFIRMADA** |
| H-F3b-1: más β en zona alta que en baja | CONFIRMADA | **CONFIRMADA**: +2,41 [2,04; 2,68] |
| H-F3b-2: β muy disperso entre edificios | CONFIRMADA | **CONFIRMADA** |
| H-F3b-3: en zona baja, más β en los altos | CONFIRMADA: +0,93 [0,51; 1,34] | **REFUTADA** según su regla: +0,39 [−0,05; 0,79] |

Intervalos de la variante central. H-F3b y H-F3c de la F3 siguen REFUTADAS, por la censura del Monte Carlo. **La predicción de que las tres de la F3b se mantendrían falló en una.**
«Refutada» es la etiqueta del preregistro cuando el intervalo incluye el cero; no demuestra que la altura no influya.

## Por qué cayó H-F3b-3

Mismos edificios de zona baja, variante central, mediana de β:

| Edificios | Noviembre | Motor actual, secciones viejas | Motor actual, secciones nuevas |
|---|---|---|---|
| Bajos (N ≤ 5), 120 | 4,67 | 4,87 (117 cumplen) | 4,77 |
| Altos (N ≥ 9), 126 | 5,60 | 5,56 (120 cumplen) | **4,91** |

La ventaja se pierde al cambiar las secciones, no al cambiar el motor de cálculo. En los altos la viga pasa de 672 a 594 mm de alto en promedio: el buscador actual encuentra secciones más
ajustadas. **La reserva de los edificios altos era en buena parte sobredimensionamiento del optimizador viejo**, no una propiedad de la norma. Es un análisis posterior, descriptivo.

## Confiabilidad

| Variante central | Noviembre | Ahora |
|---|---|---|
| Edificios | 1.348 | 1.413 |
| β, mediana | 6,11 | 6,17 |
| β < 3,8 | 6,4 % | 2,3 % |
| β < 3,8 en zona baja | 13,4 % | 1,4 % |

Con el supuesto pesimista (variante alta), 49 % queda por debajo de 3,8, casi igual que antes (50 %): el resultado depende mucho de las distribuciones supuestas.

## Puertas de calidad

- **Q1**, contra un Monte Carlo nuevo de 10⁶ muestras: 690 pares, 100 % a 0,10 o menos, mediana 0,006.
- **Q2:** 0,26 % de elementos imprecisos (tope 1 %; antes 0,40 %). Ninguno es el crítico de su edificio.
- **Q3**, 200 columnas al azar contra muestreo direccional: 99,5 % a 0,10 o menos, mediana 0,015.

## Error encontrado y repetición

La única columna que no coincidió en Q3 (caso 237) destapó un defecto del estimador corregido: si un punto que no convergió quedaba dentro del techo de β y el bueno apenas afuera (8,03 contra 8), descartaba el
bueno. Daba 7,64 con CoV de 1,0, marcado como impreciso; el valor es 7,99, igual por otros dos métodos. Se corrigió, con prueba, y se repitió todo **después de ver los resultados**. El veredicto de arriba es el de
la primera evaluación.

**Repetición:** β idéntico en los 1.413 edificios y las tres variantes, y mismos veredictos. En Q3 coinciden las 200 columnas (diferencia máxima 0,06) y los elementos imprecisos bajan a 0,18 %.

## Edificios nuevos

Los mismos 2.048 casos. Con solución, 1.413 contra 1.348: 92 la ganan (73 de zona baja) y 27 la pierden (21 de zona alta). En los 1.321 comunes, mediana del cambio:

| Zona | Costo | Acero | Concreto |
|---|---|---|---|
| Alta | +9,9 % | +31,0 % | 0 % |
| Intermedia | +7,9 % | +23,1 % | 0 % |
| Baja | −6,0 % | +0,9 % | −11,1 % |

Solo comparan dos versiones del motor; no son costos de obra. Las causas no se midieron por separado.

## Qué no prueba

- **Calculado antes de #1588**, con la losa a las vigas como uniforme de igual total: el momento de gravedad de las vigas quedó corto (8 % en la mediana del máximo). No se ha repetido.
- Corpus sintético sin ponderar, distribuciones supuestas, β por elemento y no del edificio como sistema; solo carga gravitacional.
- **Los demás experimentos con el corpus viejo no se repitieron** (subrogados, viento, cimentación): ver [VERSION_MASA_SISMICA.md](VERSION_MASA_SISMICA.md).

## Reproducir

`generar.py --m 11 --salida …/corpus_2026_12`, `verificar_columnas_307.py`, `confiabilidad_f3.py --corpus …` y `confiabilidad_f3b.py --estimador 2 --corpus … --f3 … --q3 …`, en
`scripts/memorias_sinteticas/`. Datos: `corpus_2026_12/`, `f3_2026_12/` y `f3b2_2026_12/` (primera evaluación; la repetición, en `repeticion/`).
