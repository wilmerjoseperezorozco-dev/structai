# ¿Cuántas estaciones publican caudal con una curva sin renovar? (EN25)

Fecha: 2026-12-24. Ciclo DVT. Issue #1496.

**Exposición previa:** solo se listaron los nombres y tamaños de los archivos del IDEAM. Se conocen las series de Las Varas y Las Flores (EN11).

## Hipótesis

Más del 10 % de las estaciones activas y evaluables publica el caudal con una curva nivel–caudal sin cambio detectable en 10 años o más.

## Datos

- 935 estaciones tienen caudal y nivel medio diario. Pesan 799 MB: se toma una **muestra al azar de 300** (semilla 1496) y se leen los últimos 230 KB de cada archivo (unos 16 años), sin guardarlos.
- **Activa:** publica caudal después del 2023-01-01.

## Método

1. **Curva de referencia:** mediana del caudal por centímetro de nivel, en los últimos 365 días con los dos datos. Se interpola entre niveles y no se extrapola.
2. **Evaluable:** se arma la curva con los días pares y al menos el 90 % de los impares cae a ±2 % (o ±0,02 m³/s). Si no, NO EVALUABLE.
3. **Año con la misma curva:** 30 días comparables o más y al menos el 90 % dentro de esa tolerancia. Un año sin días suficientes se salta.
4. **Edad:** años entre el último dato y el año más antiguo con la misma curva, sin un año distinto en medio.

## Reglas

- **CONFIRMADA:** el límite inferior del IC95 (Wilson) de la proporción con edad de 10 años o más supera el 10 %.
- **NO_CONFIRMADA:** el límite superior queda en 10 % o menos. En otro caso, **NO_CONCLUYENTE**.
- **Controles:** Las Varas debe dar una curva anterior a agosto de 2021 y Las Flores una posterior. Si alguno falla, **NO_EVALUABLE**.

## Qué no prueba

Una curva antigua no es una curva mala: en un cauce de roca puede seguir siendo válida. El resultado es «sin renovar», nunca «caudal falso». Tampoco dice si hubo aforos que confirmaron la curva vieja. No se publican códigos de estación, solo totales.
