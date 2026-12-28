# Edificios de prueba al día y confiabilidad con FORM corregido (F3b-2)

Fecha: 2026-12-27. Ciclo DVT. Issue #307. **β es informativo: no cambia factores de la NSR-10 ni aprueba diseños (#18).**

## Por qué

- 294 de los 1.348 edificios del corpus de noviembre ya no cumplen con el motor actual ([resultados](RESULTADOS_307_APRENDIZAJE_ACTIVO.md)).
- En algunas columnas FORM oscila y el muestreo de la F3b queda mal centrado: en una daba β 8,0 y es 6,7.

## Exposición previa

**No es ciega.** Se conocen los resultados de la F3 y la F3b de noviembre, y los de la F3b repetida con la geometría vieja y el motor actual. El estimador corregido se probó en 37 columnas del
corpus viejo (28 con problemas): coincide con el muestreo direccional a 0,07 o menos y su CoV es de cerca de 1 %. Al fijar este texto la optimización de los edificios nuevos ya
corre, pero no se ha mirado ninguno ni se ha calculado un solo β.

## Edificios

Los mismos 2.048 casos (Sobol, semilla 275), optimizados otra vez con el motor actual, en `data/memorias_sinteticas/corpus_2026_12/`. **El corpus viejo se conserva**, porque
otros experimentos dependen de él.

## Estimador corregido

1. Un punto de diseño **por modo de falla** (en columnas: el conjunto y el axial). Si HL-RF no converge, se repite con paso recortado.
2. Muestreo por importancia sobre la **mezcla** de esos puntos, 200.000 muestras, y 1.000.000 si el CoV pasa de 0,10. Es insesgado con cualquier centro.
3. Sin ningún punto confiable, Monte Carlo directo de resguardo, como antes. El techo de β sigue en 8.

En las vigas el centro de la muestra no cambia. El estimador viejo se conserva para poder repetir lo anterior.

## Puertas de calidad, antes de mirar hipótesis

- **Q1 y Q2:** las de la F3b, sin cambios. Para Q1 se repite el Monte Carlo de la F3 (10⁶ muestras) con los edificios nuevos.
- **Q3, nueva:** 200 columnas al azar bajo el techo, una por edificio, contra muestreo direccional, que no usa FORM: |Δβ| ≤ 0,10 en el 95 % o más.

Si una falla, las hipótesis no se evalúan.

## Hipótesis

Las de la F3 (H-F3a, H-F3b, H-F3c) y la F3b (H-F3b-1, -2 y -3), con los mismos criterios, la misma regla de tres variantes y una sola evaluación.

**Predicción:** las tres de la F3b se mantienen; H-F3a también. H-F3b y H-F3c de la F3 siguen sin poder discriminar, por la censura.

Descriptivo, sin criterio: cuántos casos tienen solución, y cambio de costo, acero y β en los pares que la tienen en ambos corpus.

## Qué no prueba

- El corpus es sintético y sin ponderar; las distribuciones son supuestos; β es por elemento.
- **No se repiten** los demás experimentos que usan el corpus viejo (subrogados, viento, cimentación): siguen como estaban, con su aviso.
