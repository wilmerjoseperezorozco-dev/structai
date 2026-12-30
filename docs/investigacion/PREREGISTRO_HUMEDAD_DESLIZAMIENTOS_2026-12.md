# Preregistro: humedad previa del suelo y movimientos en masa en Colombia (2026-12-29)

Se sube **antes de cruzar con la lluvia los deslizamientos de DesInventar 1998-2017 de la Andina y la Pacífica**. Programa congelado: `scripts/satelite/humedad_deslizamientos.py`.

## Qué se pregunta

La regla de lluvia de 5 días reconoce los días con deslizamientos reportados (AUC 0,775), pero con muchas falsas alarmas (`RESULTADOS_UMBRALES_Y_FORMULAS.md`). El libro dice que un suelo ya húmedo falla con menos lluvia. ¿Se nota en los reportes
de aquí, y sirve para avisar mejor?

**Antecedente propio, en contra.** En el Caribe (#603), la lluvia máxima diaria con lluvia previa **no superó** a la lluvia de 5 días (AUC 0,724 frente a 0,754). Esta prueba es distinta en tres cosas: usa un balance con evapotranspiración, lo suma a la
lluvia de 5 días en vez de reemplazarla, y mira otras regiones. El resultado del Caribe no se reescribe.

**Antecedentes de otros.** Ya hay umbrales de lluvia previa para los Andes colombianos y trabajos con humedad de satélite o de modelo. La idea general no es nueva. Lo que se aporta es medir falsas alarmas en eventos no vistos, contra una alternativa simple.

## Datos

| | Fuente | ¿Ya se había mirado? |
|---|---|---|
| Lluvia diaria por municipio, 1998-2024 | CHIRPS v3 | Sí |
| Eventos para ajustar | UNGRD 2019-2024, 4 206 pares municipio-día | Sí, varias veces |
| **Eventos para comprobar** | DesInventar «Deslizamiento», Andina y Pacífica | **No.** Solo se contaron: 5 385 pares en 1998-2017, por región, año y día del mes |
| Evapotranspiración | 3,992 − 0,000415 × altitud (mm/día), de 346 cuencas de CAMELS-COL; R² 0,61 | No depende de los deslizamientos |

No hace falta descargar nada. Se usan los eventos de 2000 a 2017; los dos primeros años llenan el suelo y permiten el control falso. Los del Caribe quedan fuera porque ya se usaron en #603.

## Cómo se mide

- **L5:** lluvia de 5 días que termina el día del reporte.
- **S:** agua guardada en un suelo de 100 mm **antes** de esos 5 días. Los 100 mm vienen del estudio de cuencas; no se ajustan con deslizamientos.
- **A15:** lluvia de los 15 días **antes** de esos 5. Es la alternativa simple.
- Cada modelo es una logística con los coeficientes de 2019-2024, que quedan escritos en `humedad_deslizamientos_explorar.json`. **No se reajusta nada con DesInventar.**
- **Falsas alarmas:** porcentaje de días sin evento por encima del umbral que detecta el 80 % de los eventos. El umbral se fija dentro de cada muestra, igual para todos los modelos: se comparan modelos, no se ofrece un umbral operativo.
- Un día cuenta como «sin evento» si el municipio no tiene ninguno a 7 días o menos.
- Los intervalos sortean departamentos completos (15).

## Hipótesis

| | Enunciado | Se confirma si |
|---|---|---|
| **H1** | A igual lluvia de 5 días, el mismo municipio y la misma fecha de otros años, el suelo estaba más húmedo antes de los eventos | Razón mayor que 1 por cada 10 puntos de humedad |
| **H2** | L5 + S da menos falsas alarmas que L5 | Diferencia mayor que 0 |
| **H3** | L5 + A15 da menos falsas alarmas que L5 | Diferencia mayor que 0 |
| **H4** | L5 + S da menos falsas alarmas que L5 + A15 | Diferencia mayor que 0 |

Las cuatro se corrigen juntas (Holm, 2,5 % de una cola). Una hipótesis que no pasa y cuyo intervalo incluye 0 es **no concluyente**; si el intervalo queda del lado contrario, **no confirmada**.

**Para que llegue a un motor** no basta con confirmar: la baja debe ser de **5 puntos o más**. Menos que eso se publica como relación, sin tocar StructAI.

## Lo que se vio al explorar (2019-2024, ya abierto)

| | Resultado |
|---|---|
| H1, comparación emparejada | Razón 1,51 [1,28; 1,70] |
| Control falso: humedad de la misma fecha un año antes | 0,98 [0,91; 1,05]: sin efecto, como debe ser |
| Falsas alarmas ajustando en 2019-2022 y probando en 2023-2024 | L5 42,0 %; L5 + S 38,9 %; L5 + A15 40,0 % |
| Diferencia L5 − (L5 + S) en 2023-2024 | 3,1 puntos [−0,8; 5,8] |
| Falsas alarmas dentro de la muestra, 2019-2024 | L5 42,6 %; L5 + S 41,0 %; L5 + A15 40,5 % |

**Lo que se espera:** H1 y H3 pasan, H2 queda dudosa y **H4 no pasa**. Si es así, el suelo húmedo importa, pero contar la lluvia de 15 días basta y el balance sobra.

**Antes de congelar** se probaron otras variables con estos mismos datos: lluvia de 1, 2, 30, 60 y 90 días, un suelo de 200 mm, agua subterránea lenta y diferencias frente a lo normal de la fecha. Algunas dieron números parecidos o algo mejores. Se eligió S por
ser la misma medida ya confirmada en cuencas, no por ser la mejor.

## Potencia

Con la dispersión entre departamentos de 2019-2024 y el corte más exigente de Holm:

| Baja verdadera | H2 | H3 | H4 |
|---:|---:|---:|---:|
| 1 punto | 8 % | 15 % | 15 % |
| 2 puntos | 39 % | 65 % | 65 % |
| 3 puntos | 79 % | 97 % | 97 % |

Una baja de 1 o 2 puntos puede quedar sin confirmar. Una de 5 puntos, la que serviría, se vería casi con seguridad.

## También se informa, sin cambiar el veredicto

Por región; sin los días 1 y 15 (en DesInventar hay algo más de reportes esos días); sin 2010-2011; con suelos de 50 y 200 mm; y el control falso.

## Límites

- La fecha es la del reporte, no la de la falla, y un municipio poblado reporta más.
- La lluvia es un promedio municipal de satélite: suaviza los aguaceros locales.
- El balance usa una sola capacidad de suelo y no conoce la geología ni el nivel freático.
- **No es un sistema de alerta ni predice el día o el lugar de un deslizamiento.** Aun con el mejor modelo, unos 4 de cada 10 días sin evento quedarían marcados.

## Fase 2, opcional

La UNGRD publica 1 273 registros de movimientos en masa de 2025, sin mirar. Repetir allí la prueba exige leer la lluvia de 2025 (cerca de 1 GB de transferencia). Llevaría su propia adenda antes de abrirse.
