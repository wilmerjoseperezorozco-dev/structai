# Resultados: el motor de licuación frente a los casos de Chile (2026-12-29)

Reglas: `PREREGISTRO_LICUACION_CHILE_2026-12.md`, commit 1584ee0b, publicado antes de medir. Se corrió **una vez**, sin cambios al programa. Cifras: `packages/motor-licuacion/validacion/chile_resultados.json`.

## En breve

**El motor no distingue los sitios que licuaron de los que no.** Marcó FS < 1 en 37 de 39 sitios. Detecta casi todos los que licuaron porque marca casi todos. Leer el LPI en vez del FS no lo arregla.

| | Resultado | Hacía falta | Veredicto |
|---|---|---|---|
| **H1** Detecta los que licuaron | 15 de 16 (94 %) [74; 100] | 14 | Confirmada |
| **H2** Reconoce los que no (principal) | **1 de 23 (4 %)** [0,2; 19] | 16; en contra con 7 o menos | **En contra** |
| **H3** El LPI es mayor donde licuó | AUC 0,40; p = 0,86 | 0,70 y p ≤ 0,05 | No confirmada |
| **H4** LPI > 5 acierta más que FS < 1 | −8 puntos [−21; 5] | IC90 sobre 0 | No confirmada |

Entre corchetes, IC90.

**H1 no es un mérito.** Decir siempre «licúa» habría acertado 16 de 39. El motor también acertó 16 de 39 (15 + 1).

El LPI mediano fue 3,5 donde licuó y 8,7 donde no: al revés de lo esperado, aunque la diferencia no es concluyente. LPI > 5 marca 7 de 16 y 14 de 23; LPI > 15, 2 de 16 y 7 de 23.

## ¿Depende de lo que se supuso?

| Variante | Detecta | Reconoce | AUC del LPI |
|---|---:|---:|---:|
| Principal | 15/16 | 1/23 | 0,40 |
| 62 sitios, sin exigir finos | 25/26 | 2/31 | 0,59 |
| Sondeo a 300 m o menos | 11/12 | 1/20 | 0,40 |
| Solo Maule | 15/16 | 1/22 | 0,38 |
| Aceleración × 0,8 | 13/16 | 4/23 | 0,42 |
| Aceleración × 1,25 | 15/16 | 0/23 | 0,37 |
| Agua 1 m arriba / abajo | 15/16 | 2/23 y 1/23 | 0,44 y 0,37 |
| Suelo 1 kN/m³ menos / más | 15/16 | 2/23 y 1/23 | 0,39 y 0,39 |

H2 sale en contra en todas. H1 deja de cumplirse si la aceleración real fuera 20 % menor (13 de 16). H3 y H4 no se confirman en ninguna.

Por sondeo, comparable con #330: FS < 1 en 33 de 35 donde licuó y en 36 de 38 donde no. En #330 el motor reconoció 3 de 22 sondeos sin licuación. **Son dos bases, dos tipos de sismo y el mismo defecto.**

## Comprobación del programa

- Se recalculó el FS por otro camino, con las fórmulas escritas aparte. Coincide el veredicto en 71 de 73 sondeos. En los otros dos (76-2 y 155-2) la capa crítica cruza el nivel del agua: el motor evalúa su parte saturada y la cuenta aparte la omitía.
- Las etiquetas de las fichas coinciden con la tabla de la base. En los sitios 11 y 184, marcados como «licuó», ninguna señal de campo figura con «sí»; sin ellos, el motor detecta 13 de 14.

## Visto después de medir (exploratorio, no confirma nada)

- **13 de los 23 sitios sin licuación son del tipo «Building»** (16 contando otros edificios), frente a pocos de los que licuaron, que son sobre todo terreno libre. Un edificio, su pavimento o su cimentación pueden ocultar la señal. Parte de las falsas alarmas puede ser de la etiqueta, no del motor.
- **La aceleración sola ordena mejor (AUC 0,72) que el LPI (0,40).** Es una relación vista después y con aceleraciones estimadas: no es una regla.
- El espesor que licúa según el motor es mayor donde no se vio nada (3,9 m frente a 2,0 m).

## Qué cambia en StructAI

**La fórmula, los coeficientes y los cortes no cambian**, como estaba escrito. Ajustarlos con estos sitios sería acomodar el motor a la respuesta.

- **Se propone una versión nueva del aviso.** Hoy dice que el motor «detecta, no discrimina» con el dato de NGL. Falta decir que se repitió en subducción (1 de 23) y que el LPI tampoco discrimina. Está en un paquete de evidencia con huella: exige versión nueva y revisión humana.
- **No se propone leer el LPI en vez del FS.** La hipótesis falló.
- **Uso honesto:** un FS < 1 pide estudiar más; no permite afirmar que el sitio licuará. Un FS ≥ 1 tampoco lo descarta: de los 2 sitios que el motor descartó, uno licuó.

## Límites

- «Sin manifestación en superficie» no es «no licuó».
- 41 de los 42 sitios elegidos son de un solo terremoto, Mw 8,8. No se extiende a toda la subducción ni a Colombia.
- Aceleración estimada, energía del martillo probablemente nominal y sondeos casi todos posteriores al sismo.
- Mide el procedimiento **tal como está en el motor** (curva de NCEER con ajustes de Boulanger e Idriss, evaluado golpe a golpe). No es un veredicto sobre los métodos originales, que se calibraron con una capa crítica elegida por expertos.
- Con 23 sitios, el reconocimiento real puede llegar a 19 %.

## Hallazgo: 2 de 5 (provisional)

La dificultad ya se había informado para Chile. Lo propio es la medida preregistrada de este motor, que el LPI tampoco separa, y los datos defectuosos de la base: ceros en el nivel del agua y sondeos copiados.

**Estos sitios ya están vistos** y no sirven para confirmar una versión futura del motor.

Fuente de datos: Montalva et al. (2021), DesignSafe, DOI 10.17603/ds2-g3yc-6z20.
