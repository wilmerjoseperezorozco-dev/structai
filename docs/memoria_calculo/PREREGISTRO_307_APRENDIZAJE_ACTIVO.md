# ¿El kriging con aprendizaje activo abarata la confiabilidad de los pórticos?

Fecha: 2026-12-27. Ciclo DVT. Issue #307, fase K1. **β es informativo: no cambia factores de la NSR-10 ni aprueba diseños (#18).**

## Exposición previa

- Se conocen los resultados de la F3 y la F3b, corridos con la masa sísmica anterior.
- Se ensayaron cuatro edificios (4, 1, 454 y 1079) para ver tiempos y convergencia, **sin mirar los aciertos**. Quedan fuera de la muestra. En ellos el
  estimador fue entre 11 y 30 % del tiempo total, y el kriging gastó **más** procesador que la referencia. H3 no es ciega.
- El programa se corrigió antes de este registro: paraba demasiado pronto en el problema de las cuatro ramas.

## Enmienda al issue, antes de medir

- **La referencia ya no es Monte Carlo puro.** Desde la F3b es FORM con muestreo por importancia (200.000 puntos). Se compara contra ella, que es la vigente, y se
  corre de nuevo con el motor actual.
- **Se añade FORM solo.** Usa pocas llamadas; si acierta igual, el kriging sobra.
- **Se excluyen del acierto los edificios con β en el techo (8):** ahí todos los métodos coinciden por regla e inflarían el resultado.

## Datos y método

- 160 edificios al azar (semilla 307) de los 1.348 con solución en `corpus.csv`. Variante central. Se rehace el diseño con el motor actual y se conserva la geometría del
  corpus. Los que ya no cumplan se cuentan y no se reemplazan.
- **Kriging:** población de 10.000 puntos de importancia centrada en el punto de FORM, independiente de la de referencia. 12 puntos iniciales, hasta 200 llamadas por elemento.
  Para cuando U ≥ 2 en toda la población tres veces seguidas y ya se vio al menos una falla. Si no lo logra, **no hay β**.
- **β del edificio:** el menor de sus elementos. Un elemento sin converger deja al edificio sin β y cuenta como desacierto.
- **Costos:** llamadas a la función de estado límite y tiempo de procesador, con FORM sumado en ambos, solo en los elementos que se muestrean.

## Hipótesis

- **H1.** El kriging da |Δβ| ≤ 0,05 en el 95 % o más de los edificios. CONFIRMADA si la fracción llega a 95 % y su límite inferior de Wilson (95 %) a 90 %; NO_CONFIRMADA si no
  llega a 95 %; si no, NO_CONCLUYENTE.
- **H2.** Usa 10 veces menos llamadas o mejor (mediana por edificio; IC95 por remuestreo de edificios).
- **H3.** Usa 10 veces menos tiempo de procesador o mejor (igual que H2).
- **H4.** FORM solo cumple el criterio de H1.

H2 y H3: CONFIRMADA si el IC95 queda en 10 o más; NO_CONFIRMADA si la mediana es menor que 10; si no, NO_CONCLUYENTE. No se evalúa nada con menos de 60 edificios bajo el techo.

**Predicción:** H1 y H2 pasan. H3 no pasa: la función de estado límite es una fórmula y casi no cuesta. H4 no la sé.

Descriptivos: qué parte del tiempo total es el estimador, y desde qué costo por llamada el kriging sale más barato.

## Referencia con la masa sísmica corregida

Se repite la F3b completa (1.348 edificios, tres variantes) sin cambiar su método, en `data/memorias_sinteticas/f3b_masa2026/`. Las cifras anteriores se conservan. Los edificios que
ya no cumplan salen del grupo, así que la comparación con lo anterior se hace pareada, solo con los que cumplen en ambas.

## Qué no prueba

- No prueba el método con análisis costosos (no lineales, dinámicos): aquí el estado límite es una fórmula.
- Las distribuciones son supuestos sin calibrar y β es por elemento, no del sistema.
