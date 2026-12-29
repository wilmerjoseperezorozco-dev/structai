# ¿Cuánto cambia el caudal cuando se renueva la curva? (EN25e)

Fecha: 2026-12-27. Ciclo DVT. Issue #1582. Continúa EN25d (#1512).

**Exposición previa.** Las series horarias de las 371 estaciones ya se leyeron para calcular la edad de la curva actual. Se vieron conteos y, en 9
estaciones **sin** cambio real, razones cercanas a 1. No se ha calculado el tamaño de ningún cambio.

## Datos

Pares de nivel y caudal de la misma hora, 371 estaciones activas del IDEAM, todos los años con datos. No se publican códigos.

## Método

1. **Curva de cada año:** mediana del caudal por centímetro. El año sirve si tiene 60 días o más con pares y, con la curva de los días pares, el
   90 % de las horas de los impares cae a ±2 % (o ±0,02 m³/s). Un año con dos curvas no pasa y se salta.
2. **Renovación:** dos años útiles consecutivos, separados 3 años o menos, en los que **menos del 90 %** de las horas del año viejo cae en esa tolerancia
   al pasarla por la curva del nuevo. Se exigen 30 días en el rango común; no se extrapola.
3. **Tamaño del cambio:** en las horas del año viejo, la mediana de |ln(caudal nuevo / caudal viejo)| para el mismo nivel, expresada en %. En **aguas altas**
   son los niveles sobre el percentil 90 del año viejo que caen en el rango común (5 días o más); en **aguas bajas**, bajo el percentil 25.
4. **Corrimiento del cero:** si al sumar un desfase constante al nivel (hasta ±300 cm) el 90 % de las horas vuelve a la tolerancia, el cambio se marca
   como corrimiento. Puede ser el lecho o la mira y no se distingue: **se excluye del análisis principal** y se informa aparte.
5. **Duración:** años entre el primer año útil de la curva vieja, tras una renovación anterior, y su último año. Si no se ve la renovación anterior, la duración es
   un mínimo y no entra en H7.

## Hipótesis

- **H6.** La mediana entre estaciones del cambio en aguas altas supera el 10 %. Cada estación aporta la mediana de sus renovaciones. IC97,5 por remuestreo de
  estaciones (10.000). CONFIRMADA si el límite inferior supera 10 %; NO_CONFIRMADA si el superior es de 10 % o menos; si no, NO_CONCLUYENTE. Con menos de 30
  estaciones, NO_EVALUABLE.
- **H7.** El cambio en aguas altas crece con la duración: correlación de Spearman positiva con p < 0,025, permutando la duración **dentro** de cada estación si
  tiene varias y entre estaciones si tiene una. Con menos de 30 renovaciones de duración conocida, NO_EVALUABLE. **Predicción: no pasa**, porque las curvas se cambian
  cuando los aforos se apartan, no por antigüedad.

Sensibilidad obligatoria de H6: con los corrimientos del cero incluidos, y con umbral de renovación de 5 % en vez de 2 %.

## Qué no prueba

- Las curvas se renuevan cuando hay motivo: el tamaño medido **no** es el error de las curvas que siguen sin renovar. Es lo que ha pasado cuando se renovaron.
- El rango común deja por fuera las crecientes mayores que las vistas en ambos años.
- No dice cuál de las dos curvas es mejor.
