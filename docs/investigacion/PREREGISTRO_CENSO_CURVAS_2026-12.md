# Censo de curvas nivel–caudal sin renovar (EN25b)

Fecha: 2026-12-27. Ciclo DVT. Issue #1512. Continúa [EN25](RESULTADOS_CURVAS_VENCIDAS.md).

**Exposición previa:** se conocen los totales de EN25 en 300 estaciones (semilla 1496). De las otras 635 solo se han listado nombres y
tamaños. Los archivos se descargaron con permiso de Wilmer y no se han leído al publicar este documento.

## Hipótesis

- **H1 (confirmatoria).** En las **635 estaciones que no entraron en EN25**, más del 10 % de las activas y evaluables publica el caudal
  con una curva sin cambio detectable en 10 años o más.
- **H2 (confirmatoria).** Lo mismo en las 935, contando también las estaciones que solo evalúa el método B.

Se corrigen juntas con Holm: H1 y H2 usan el límite inferior de Wilson al 97,5 %.

## Datos

Series completas de caudal y nivel medio diario del IDEAM, 935 estaciones, 799 MB. No se publican datos ni códigos de estación.

## Método A (el de EN25, sin cambios)

`contrato_motor.curva_gasto.edad_curva`. Activa: caudal posterior al 2023-01-01. La única diferencia es que se lee la serie completa.

## Método B, para las que A no puede evaluar

El promedio diario del nivel no reproduce el promedio diario del caudal cuando el río sube y baja en horas. B no exige que cada día caiga
en la curva: mira si el **sesgo** cambia.

1. La misma curva de referencia de los últimos 365 días. Cada día da la razón caudal publicado / caudal de la curva.
2. Los días se separan en nivel bajo y alto (mediana del nivel en el último año).
3. **Evaluable por B:** con la curva de los días pares, en los impares la mediana de la razón queda a ±1 % en las dos mitades y al menos
   el 80 % de los días a ±15 %.
4. **Año con la misma curva:** 30 días comparables o más en alguna mitad, y la mediana a ±2 % en cada mitad que los tenga. La edad se
   cuenta igual que en A.

**Compuerta:** B se corre también en las estaciones que A evaluó. Solo se usa si acierta «10 años o más» en al menos el 90 % de ellas y
no marca como antigua más del 5 % de las que A da como nuevas. Si no pasa, H2 es **NO_EVALUABLE** y no se cambia B.

## Reglas

- **CONFIRMADA:** límite inferior mayor que 10 %. **NO_CONFIRMADA:** límite superior de 10 % o menos. Si no, **NO_CONCLUYENTE**.
- **Controles:** Las Varas con curva de 2020 o antes y Las Flores de 2021 o después. Si alguno falla, todo es NO_EVALUABLE.
- **Sensibilidad obligatoria:** la proporción con todas las activas en el denominador, como si ninguna no evaluable tuviera curva antigua.

## Exploratorio, sin veredicto

- Edad de la curva por grupos y total del país.
- En las de 10 años o más, tendencia del nivel bajo anual (percentil 10) desde que empezó la curva. Un nivel bajo que se corre es motivo
  para revisar, **no prueba** de cambio del cauce: la sequía hace lo mismo.
- Cuántas de las 470 estaciones de caudal máximo de #1568 usan una curva de 10 años o más.

## Qué no prueba

Una curva antigua puede seguir siendo válida. El resultado es «sin renovar», nunca «caudal falso». Los aforos no están en los archivos
públicos revisados.
