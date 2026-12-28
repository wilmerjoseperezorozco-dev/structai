# Resultados: kriging con aprendizaje activo en la confiabilidad de los pórticos

Fecha: 2026-12-27. Issue #307, fase K1. [Preregistro](PREREGISTRO_307_APRENDIZAJE_ACTIVO.md). **β es informativo: no aprueba diseños (#18).**

**Conclusión: no se adopta aquí.** El kriging acierta cuando responde, pero no responde en 16 de 98 edificios y tarda unas 20 veces más que el método vigente. Serviría donde
cada llamada sea un análisis de verdad, no una fórmula; eso falta probarlo.

## Hipótesis

De 160 edificios, 122 cumplen con el motor actual; 24 tienen β en el techo y **98 se evalúan**.

| | Resultado | Veredicto |
|---|---|---|
| **H1.** Kriging con \|Δβ\| ≤ 0,05 en ≥ 95 % | 82 de 98, 84 % [75; 90]. Los 16 restantes **no convergieron** | NO_CONFIRMADA |
| **H2.** ≥ 10 veces menos llamadas | 1.136 veces menos [1.117; 1.158] | CONFIRMADA |
| **H3.** ≥ 10 veces menos procesador | 0,048 [0,046; 0,049]: **unas 21 veces más** | NO_CONFIRMADA |
| **H4.** FORM solo con \|Δβ\| ≤ 0,05 en ≥ 95 % | 42 de 98, 43 % [34; 53] | NO_CONFIRMADA |

La predicción falló en H1. Un segundo programa, sin código en común, recalculó las cuatro cifras desde `elementos.csv` y coincide.

## Lectura

- **Cuando converge, acierta:** en 547 de 575 elementos, con error máximo de 0,025 en β. Cuando no converge, se abstiene; no dio ningún β malo.
- **Los 28 sin converger son columnas.** En 26 tampoco converge FORM, y ahí la referencia también es imprecisa.
- **FORM solo no basta.** En las vigas da en promedio 0,05 de más en β, del lado optimista.
- **Cuándo convendría:** con el costo medido, el kriging empieza a salir más barato desde unos 15 µs por llamada, si las llamadas de la referencia no se pueden agrupar. Es una
  extrapolación: no se probó con ningún modelo más caro.
- **El techo del ahorro:** el estimador es el 43 % del tiempo total y el diseño el resto. El 70 % del tiempo del estimador se va en elementos con FORM sin converger por encima del techo, donde
  corre un Monte Carlo de resguardo. Eso no lo arregla el kriging.

## Exploratorio, decidido después de medir

Se repitieron los 28 elementos con pasos de FORM recortados (`form_amortiguado`) y el mismo muestreo de 200.000 puntos:

- El CoV mediano de Pf baja de 0,60 a 0,011. Uno sigue mal, con 0,35.
- β cambia hasta 1,29: en un elemento la referencia daba 8,0 y ahora da 6,71. **La referencia vigente puede ser optimista en esas columnas.** Ya las marcaba como imprecisas, y en la muestra
  solo 2 de 122 edificios tienen un elemento crítico así.
- El kriging sigue sin converger en ninguno de los 28. Una explicación posible es la arista entre dos modos de falla, que un núcleo suave representa mal; no se comprobó.

Para adoptar este FORM en la F3b hace falta otro preregistro.

## Referencia con el motor actual (F3b, 1.348 edificios)

- **294 edificios (22 %) ya no cumplen** con la geometría del corpus: 157 de 401 en zona intermedia, 128 de 589 en alta y 9 de 358 en baja. Primer motivo: deriva en 147, gancho en nudo exterior en 97,
  refuerzo de columna en 35 y de viga en 15. El gancho no depende de la masa: son **todas las correcciones del motor desde noviembre**, no solo la sísmica.
- En los 1.054 que cumplen en ambas, variante central: mediana de β de 6,13 a 6,25; cambio de 0,05 o menos en el 70 %; por debajo de 3,8 pasan de 7,1 a 2,8 %. En zona baja, de 13,8 a 2,0 %.
- **Los veredictos de la F3b no se reevalúan.** Su puerta Q1 compara con el Monte Carlo de la F3, hecho con los diseños viejos, y falla (66 % contra 95 %). Esa puerta ya no mide el
  estimador, pero no se salta. Q2 sí pasa: 0,50 % de elementos imprecisos.
- **El corpus está desactualizado:** no debe usarse como «óptimos» del motor actual sin regenerarlo.

## Límites

- Distribuciones supuestas, β por elemento, un solo tipo de estructura y una sola variante para el kriging.
- El tiempo se midió con ocho procesos a la vez en un computador personal. El cociente es más confiable que los segundos.
- K2 (otros estados límite) y K3 (AK-SS) siguen abiertas.

## Archivos

`scripts/memorias_sinteticas/`: `aprendizaje_activo.py`, `ak_307.py` y `comparar_f3b_masa.py`. Datos en `data/memorias_sinteticas/ak307/` y `f3b_masa2026/`. Pruebas en
`packages/eval-stats/tests/test_aprendizaje_activo.py` y `test_ak_307.py`: el problema de cuatro ramas contra Monte Carlo y casos con β exacto.
