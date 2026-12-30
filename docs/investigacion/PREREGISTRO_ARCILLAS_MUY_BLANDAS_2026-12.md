# Preregistro: la fórmula de Azzouz en arcillas muy blandas (2026-12-29)

**Pregunta.** Cc = 0,40 (e0 − 0,25) calcula la compresibilidad a partir de la relación de vacíos. ¿Se queda corta cuando e0 pasa de 2,5? Si es así, usarla ahí subestima el asentamiento.

Estas reglas se publican **antes** de calcular el Cc de los ensayos de la prueba.

## De dónde sale la hipótesis

De la base mundial CLAY-Cc/6/6203, ya vista ([RESULTADOS_ARCILLAS_SURAMERICA.md](RESULTADOS_ARCILLAS_SURAMERICA.md)). Con e0 entre 2,5 y 6 y zonas de 3 muestras o más, lo medido es 1,88 veces lo calculado (33 zonas); sin Finlandia ni Canadá, **1,37** (11 zonas). Con e0 entre 0,7 y 1,5 es 1,03 y 1,13. Esos datos crearon la hipótesis; no pueden confirmarla.

## Datos nuevos

- **Registro público del subsuelo de Países Bajos**, BRO BHR-GT, dominio público (CC0), descargado del servicio PDOK el 2026-12-29, versión del 2026-12-23. SHA-256 del archivo: `69a39dd10216e7427a7353c099778577678e239842e6cdfb8177b7685f3fdc44`. No se versiona.
- La base mundial solo tiene 9 muestras de ese país, de Rotterdam, y no viene de este registro.
- El Cc lo calculamos nosotros con la curva de cada ensayo; el registro no lo trae.

| | Muy blandas (e0 de 2,5 a 6) | Normales (e0 de 0,7 a 1,5) |
|---|---:|---:|
| Ensayos | 152 | 430 |
| Perforaciones | 109 | 283 |
| Zonas de 10 km con 3 ensayos o más | **17** | 55 |

## Qué ensayos entran

1. Arcilla según la descripción del registro. Fuera la turba, la arcilla turbosa y lo descrito como muy orgánico.
2. Gravedad específica medida de 2,3 o más. Si no se midió (58 % de las blandas) se supone 2,65. Si la real es menor, e0 sale alto y la razón baja: va **contra** la hipótesis.
3. Saturación calculada entre 0,85 y 1,10, para descartar datos incoherentes.
4. Sin ensayos marcados como irregulares ni copias.
5. Deformación final de 1 % o más: unos ensayos la anotan como fracción.

## Cómo se calcula el Cc

- Solo cuentan las cargas que superan toda carga anterior; descargas y recargas quedan fuera.
- Se toma la pendiente de cada tres cargas seguidas que abarquen al menos el doble de carga. El Cc usa la **mayor**, multiplicada por (1 + e0).
- Los ensayos de velocidad controlada se leen en cargas que se duplican y siguen el mismo cálculo.
- **No se usa la columna de deformación a 24 horas:** unos laboratorios anotan la acumulada y otros la de cada paso. La última lectura de la curva de tiempo sí es siempre la acumulada.
- Se supone que la deformación es la de ingeniería (cambio de altura sobre altura inicial), como en ISO 17892-5.

## Hipótesis y reglas

Cada zona es un voto: la mediana de medido entre calculado de sus ensayos. Los límites del 95 % son de un solo lado y salen de remuestrear zonas completas 20.000 veces.

- **H1. En arcillas muy blandas la fórmula se queda corta.** Se mide la mediana de las 17 zonas.
- **H2. El defecto es propio de las muy blandas.** Se mide la razón de las blandas dividida entre la de las normales.

| Veredicto | Regla, igual para las dos |
|---|---|
| **CONFIRMADA** | razón de 1,2 o más **y** límite inferior mayor que 1 |
| **EN CONTRA** | límite superior menor que 1,2 |
| **NO CONCLUYENTE** | lo demás |

## Si puede concluir

Con 17 zonas y la dispersión entre zonas de la base mundial (0,40 en logaritmo), H1 saldría confirmada:

| Si la razón real fuera | 1,0 | 1,1 | 1,2 | 1,37 | 1,5 |
|---|---:|---:|---:|---:|---:|
| Confirmada | 4 % | 13 % | 37 % | 79 % | 95 % |

Un efecto cercano a 1,2 probablemente quedará sin conclusión.

## Predicción

H1: cerca de 1,2 y **no concluyente**. H2: no concluyente; en la base mundial, sin Finlandia ni Canadá, ese cociente es 1,21, justo en el umbral.

## Qué se haría

- **H1 confirmada:** proponer un aviso en StructAI cuando se use esta fórmula con e0 mayor que 2,5. No una fórmula nueva.
- **H1 confirmada y H2 no:** el defecto sería de la fórmula en ese país, no de las muy blandas; el aviso no se propondría por blandura.
- **En contra o no concluyente:** no hay aviso y se retira la frase general del informe anterior.

## Límites

- Es **un solo país**. Las zonas comparten origen geológico: el resultado vale para arcillas de ese delta, no para Colombia.
- Las cargas de los ensayos pueden no llegar al tramo recto; en ese caso el Cc real sería mayor que el calculado aquí.
- La zona es una cuadrícula de 10 km, no una unidad geológica.

## Qué se vio antes de publicar

- De los ensayos de la prueba: variables de entrada, cargas y cuántos tienen la deformación decreciente, menor de 1 % o mayor que la físicamente posible. **Ninguna pendiente ni Cc.**
- Las reglas de lectura se ajustaron mirando deformaciones de turbas, limos y arcillas que no son muy blandas. Entre estas últimas hay algunas del grupo normal: se vieron unos pocos ensayos sueltos al descubrir el problema de la columna de 24 horas, sin calcular su Cc.
- Se buscaron también tablas de perforaciones marinas (PANGAEA). Solo tres sitios tienen suelos tan blandos: no se usan.

## Lo que solo se describe

Por tipo de ensayo, solo con gravedad específica medida, solo sin materia orgánica, con la pendiente final en vez de la mayor, y con cuadrículas de 5 y 20 km. Nada de esto cambia un veredicto.

Programa: `packages/motor-geotecnia/validacion/arcillas_muy_blandas.py`. Se mide una sola vez.
