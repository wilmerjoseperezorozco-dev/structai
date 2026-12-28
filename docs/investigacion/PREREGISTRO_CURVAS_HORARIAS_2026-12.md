# Curvas nivel–caudal con datos horarios (EN25c)

Fecha: 2026-12-27. Ciclo DVT. Issue #1512. Continúa el [censo EN25b](RESULTADOS_CENSO_CURVAS.md).

**Exposición previa.** Se conocen los resultados de EN25b. De los archivos horarios se vieron nombres, tamaños y las tres primeras filas de
nivel y caudal de una estación de control: su caudal horario empieza en 2018 y su nivel en 1973. El método se diseñó sabiendo eso.

## Hipótesis (H3)

En las estaciones que el nivel diario no permitió evaluar (162), más del 10 % de las que el método horario evalúa usa una curva sin cambio
detectable en 10 años o más.

## Datos

`CAUDAL_H` y `NIVEL_H` del IDEAM de las 162 y de **60 estaciones de comparación** al azar entre las 209 que el método A evaluó (semilla
1512): 912 MB, descargados con permiso de Wilmer. También el caudal medio diario ya descargado. No se publican datos ni códigos.

## Método C

1. **Curva de referencia:** mediana del caudal por centímetro con los pares de la misma hora en los últimos 365 días con los dos datos. Se
   interpola y no se extrapola. El último par debe ser posterior al 2023-01-01.
2. **Evaluable:** 60 días o más con pares; con la curva de los días pares, al menos el 90 % de las horas de los impares cae a ±2 % (o ±0,02 m³/s).
3. **Año por la vía horaria:** si tiene pares de la misma hora en 30 días o más dentro del rango, es la misma curva cuando el 90 % cae en
   esa tolerancia.
4. **Año por la vía diaria**, solo si no hay horaria: cada nivel del día se pasa a caudal con la curva, se promedia (dos lecturas o más,
   todas dentro del rango) y se compara con el caudal medio diario publicado. Con 30 días o más, es la misma curva si la mediana de la razón
   queda a ±2 % y al menos el 80 % de los días a ±5 %. Esta vía se usa en una estación solo si se cumple en su propio año de referencia.
   Si no, esos años se saltan.
5. **Resultado:** ANTIGUA si el año más viejo con la misma curva, sin uno distinto en medio, está a 10 años o más. NUEVA si antes aparece un
   año distinto. **SIN_AÑOS** si los datos se acaban antes de los 10 años: no cuenta como evaluada.

## Compuerta

En las 60 de comparación, contra el método A: C debe clasificar **30 o más**, acertar en el **90 % o más** y dar por antigua a **no más del
5 %** de las nuevas. Si no pasa, H3 es **NO_EVALUABLE** y no se cambia C con estos datos.

## Reglas

IC95 de Wilson sobre las evaluadas de las 162. **CONFIRMADA** si el límite inferior supera 10 %; **NO_CONFIRMADA** si el superior es de 10 % o
menos; si no, **NO_CONCLUYENTE**. Con menos de 30 evaluadas, **NO_EVALUABLE**.

**Descriptivo, solo si la compuerta pasa:** total del país con A y C, y el peor caso con todas las activas en el denominador.

## Qué no prueba

Las que C evalúe pueden no parecerse a las que siga sin evaluar. Una curva antigua puede seguir siendo válida: nunca «caudal falso».
