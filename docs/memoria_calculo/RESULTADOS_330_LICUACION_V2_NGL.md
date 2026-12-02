# Resultados #330: motor-licuacion v2 frente a NGL (sismos de Cetin excluidos)

- **Prerregistro:** [`PRERREGISTRO_330_LICUACION_V2_NGL.md`](PRERREGISTRO_330_LICUACION_V2_NGL.md), publicado en #330 (comentario 7358718097) antes de calcular.
- **Datos:** NGL Data Tables (DesignSafe PRJ-6435, ODC-BY 1.0). Citar a Ulmer et al. 2023, Brandenberg et al. 2020, Zimmaro et al. 2019 y la fuente de cada caso.
- **Salida:** `data/licuacion/f2_330/`.

## Población evaluada

**107 sondeos con al menos una muestra evaluable:** 85 con evidencia de licuación en superficie y 22 sin ella, de **7 sismos**.
- Chi-Chi 1999 aporta 64 y Kocaeli 1999 aporta 37. Los otros 5 sismos aportan 1 o 2 sondeos cada uno.
- 51 de los 158 sondeos con SPT y NF quedaron sin muestras evaluables. Se descartaron muestras así:

| Motivo | Muestras |
|---|---|
| Sin finos medidos | 806 |
| Plásticas | 341 |
| Sobre el NF o a más de 20 m | 628 |
| Rechazadas por el motor | 0 |

## Veredictos

| Id | Resultado | Predicción | Veredicto |
|---|---|---|---|
| **L1-V2** | Sensibilidad de V2: **0,965** (82/85), IC95 [0,93; 1,00]; no detectados con IC95 sup. **0,07** | ≥ 0,85 y no detectados ≤ 0,20 | **se cumple** |
| L1-M0 | Sensibilidad de M0: **0,941** (80/85), IC95 [0,60; 1,00] | ≥ 0,85 | **se cumple** en valor puntual; su IC95 es mucho más ancho |
| **D1** | V2 − M0: **+0,024**, IC95 [0; 0,40] | ≥ 0, y entre 0 y +0,10 | **se cumple** |
| E1 | Especificidad: **0,136 en los dos brazos** (3/22) | V2 ≤ M0, y las dos < 0,5 | **se cumple** |
| S1 | Sin Chi-Chi: sensibilidad de V2 **1,00** (41/41; 37 de esos sondeos son de Kocaeli) | dentro de ±0,10 de la global | **se cumple** |
| S2 | Con alguna muestra de FC ≥ 35 %: sensibilidad de V2 **0,985** (64/65), M0 0,954; especificidad 0 en los dos (0/14) | descriptiva | — |
| S3 | Mw < 7: n = 2. Magnitud distinta de Mw: n = 0 | descriptiva | **no medible** |

**Regla de decisión:** se cumplen las tres condiciones (L1-V2; D1 ≥ 0; sin Chi-Chi ≥ 0,80). **La v2 se propone para la API**, en un PR aparte y con aprobación de Wilmer.

## Lectura

1. **La v2 no pierde sensibilidad; en estos datos la gana un poco.** Detecta 2 sondeos más que M0: uno de Edgecumbe 1987 (FS 1,21 → 0,90) y uno de Chi-Chi (1,34 → 0,86). No deja de detectar ninguno que M0 sí detectaba.
2. **La prueba discrimina poco: es su principal debilidad.**
   - A escala de perfil, los dos brazos marcan FS < 1 en casi todo: la mediana del FS mínimo de la v2 es 0,49 con evidencia y 0,5 sin ella.
   - Con una especificidad de 0,14, la sensibilidad alta se consigue en parte "marcando todo". Para un criterio de seguridad (no dejar pasar licuaciones) eso es aceptable, pero **no demuestra que el motor separe bien un sitio que licúa de uno que no**.
   - Como se declaró, la especificidad no decide: "sin evidencia" no prueba que no licuara.
3. **Los 3 no detectados por la v2 son de Chi-Chi.**
   - En 2 el método da "no licuable" ((N1)60cs ≥ 30) en las únicas muestras con finos medidos (5 y 1 muestras).
   - Es probable que la capa que licuó sea una de las **806 muestras sin finos medidos** que la regla excluyó. Es una limitación de los datos, no necesariamente del método.
4. **Mw < 7 queda sin medir.** El punto débil más grande del #328 después de los finos (sensibilidad 0,77 con Mw < 7) **no se pudo poner a prueba**: solo hay 2 sondeos.
   - El MSF acotado de la v2 se apoya en la publicación, no en esta medición.
5. **Independencia parcial.** La v2 toma su ΔN, MSF y Kσ de B&I 2014, que calibraron con Chi-Chi y Kocaeli, y esos dos sismos son el 94 % de esta muestra. El estrato sin Chi-Chi sigue siendo casi todo Kocaeli. Con 7 sismos, los IC95 por bootstrap de sismo son frágiles.

## Texto para la advertencia (opción a), cuando la v2 se integre

> Con finos ≥ 35 %, el método detectó la licuación en 64 de 65 sondeos con evidencia en superficie (NGL, Chi-Chi y Kocaeli, #330). En los 14 sondeos sin evidencia, marcó FS < 1 en todos. Con muchos finos, el resultado es conservador y no permite descartar el fenómeno ni confirmarlo: hace falta evaluar la susceptibilidad (plasticidad, contenido de agua) en el estudio de suelos.

## Limitaciones

- La mitad de las muestras SPT no tenía finos medidos y se excluyó.
- γ es supuesto: 18 y 19 kN/m³.
- Donde falta la energía del martillo, se usa C_E = 1.
- Se usó el nivel freático declarado, sin fecha del sismo.
- Mw < 7 y las magnitudes distintas de Mw no están representadas.
- La prueba confirma la **sensibilidad**, no la discriminación.
- **El FS del motor nunca reemplaza el estudio de suelos ni la firma del ingeniero.**

## Siguiente paso

Para medir Mw < 7 y la discriminación hacen falta datos con la capa crítica elegida y sismos moderados. Las opciones son el inventario colombiano (#329) o la versión de casos procesados de NGL, si se publica.
