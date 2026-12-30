# Preregistro: el motor de licuación frente a los casos de Chile (2026-12-29)

Se sube **antes de calcular un solo factor de seguridad con datos de Chile**. Programa congelado: `packages/motor-licuacion/validacion/medir_chile.py`. Sitios elegidos: `chile_estructura.json`, en la misma carpeta.

## Qué se pregunta

En #330 el motor (v2, Boulanger e Idriss 2014) detectó 82 de 85 sondeos con licuación, pero solo reconoció 3 de 22 sin ella. ¿Pasa lo mismo en sismos de subducción? ¿Y separa mejor el índice LPI, que el motor ya calcula, que la regla de «algún FS menor que 1»?

**Antecedente en contra.** Montalva y Ruz (2017), citados en la tesis de Espinoza (Universidad de Concepción, 2021), informan que los métodos publicados fallaron en 37 a 57 % de 30 sitios chilenos. Parte de esos sitios puede estar aquí: la dificultad ya se conocía. Lo que se aporta es la medida de **este** motor.

## Datos

Montalva et al. (2021), DesignSafe PRJ-3201, DOI 10.17603/ds2-g3yc-6z20: 209 sitios. Las fichas no se versionan.

| Paso | Sitios |
|---|---:|
| En la base | 209 |
| Con golpes de SPT | 97 |
| Con perfil completo y nivel freático válido, sin copias (**comprobación**) | 62 |
| Además, finos medidos en 80 % o más de los golpes útiles (**principal**) | **42** |

Los 42 tienen 76 sondeos: **16 sitios licuaron, 23 no y 3 son marginales**. Los marginales no puntúan. 41 de los 42 son del Maule 2010.

- **Perfil completo:** 5 golpes o más, el primero a 2 m o menos, sin huecos mayores de 2 m y hasta 10 m, o hasta 5 m si termina en rechazo (N ≥ 50).
- **Nivel freático válido:** mayor que 0 y por encima del fondo. En 58 sondeos la base trae un 0; la tesis da 0,1 m como mínimo, así que se toma como casilla sin dato. 57 de los 58 están en sitios que licuaron: usarlos favorecería al motor.
- **Copias:** los sondeos del 206 son los 4 y 5 del 88, con la etiqueta contraria, y quedan en el 88, donde están sus coordenadas. Los del 174 repiten los del 64. El 133-2 repite el 100-2, a 333 km.
- **Método aplicable:** queda al menos una capa saturada no plástica, como en #330.

**Qué se ha visto:** etiquetas, golpes, agua, finos y aceleraciones, para contar y elegir. **Qué no:** ningún FS, LPI ni cruce de esas variables con la etiqueta, salvo el de los ceros del agua.

## Cómo se mide

Se corre el motor completo, por la misma función que usa la API, con el método v2.

- **(N1)60:** N por sobrecarga (tope 1,7), energía / 60 y longitud de barra, igual que en #330. La energía dice 60 % en casi todos los sondeos: probablemente es un valor nominal.
- **Peso del suelo:** 18 kN/m³ sobre el agua y 19 bajo ella, supuestos, los mismos de #330.
- **Capas:** una por golpe, hasta 20 m. Si pasan de 40, el máximo del motor, se unen las vecinas más delgadas con el N menor (solo ocurre en el sondeo 32-2, de la comprobación).
- **Finos y plasticidad:** los de la muestra más cercana. Es plástica con índice mayor que 7 o clase CL, CH, OL, OH o MH. Sin ningún dato, 5 % (solo puede ocurrir en la comprobación).
- **Aceleración y magnitud:** las de la base. La aceleración es **estimada**, no registrada.
- **Un sitio, un voto.** LPI del sitio: la mediana de sus sondeos. «FS menor que 1» en el sitio: lo dice al menos la mitad de sus sondeos.

## Hipótesis

| | Enunciado | Se confirma si |
|---|---|---|
| **H1** | El motor detecta la licuación (FS < 1) | 14 o más de 16 |
| **H2** (principal) | El motor reconoce los sitios sin licuación (ningún FS < 1) | 16 o más de 23. Con **7 o menos, en contra**: falla más de la mitad de las veces. De 8 a 15, no concluyente |
| **H3** | El LPI ordena bien: es mayor donde licuó | AUC de 0,70 o más, y p ≤ 0,05 por permutación |
| **H4** | LPI > 5 acierta más que FS < 1 | El IC90 de la ganancia en aciertos equilibrados queda sobre 0 |

Los cortes de H1 y H2 salen del tamaño de la muestra: con una detección real de 70 % se llega a 14 de 16 el 10 % de las veces; con un reconocimiento de 50 % se llega a 16 de 23 el 5 % de las veces. El LPI de 5 es el corte de Iwasaki que el motor ya usa; no se busca otro.

La pregunta es H2. Las demás se informan cada una con su propio nivel, sin reunirlas en un solo veredicto.

## Lo que se espera

H1 pasa, **H2 sale en contra**, H3 queda dudosa y H4 no pasa. Con magnitud 8,8 el método exige suelos muy densos para dar FS mayor que 1, y basta una capa débil en 20 m para marcar todo el sitio.

## Potencia

| | Si la verdad fuera | Probabilidad de verlo |
|---|---|---:|
| H1 | detecta 96,5 % / 85 % | 98 % / 56 % |
| H2 a favor | reconoce 80 % / 70 % | 93 % / 62 % |
| H2 en contra | reconoce 14 % / 30 % | 99 % / 62 % |
| H3 | AUC 0,70 / 0,77 / 0,85 | 52 % / 83 % / 98 % |

Sirve para ver una falla grande, no para afinar.

## Qué se hace con el resultado

- **Ningún resultado cambia la fórmula, los coeficientes ni los cortes del motor.** Con 39 sitios no se calibra nada.
- **H2 en contra:** se propone que el aviso del motor diga que la falta de reconocimiento se repite en subducción.
- **H3 y H4 confirmadas:** se propone guiar la lectura por el LPI antes que por el FS mínimo, sujeto a otra base.
- **H1 no confirmada:** es lo grave, porque el motor callaría sitios que licúan. Se revisa sitio por sitio antes de cualquier despliegue que toque licuación.
- Los avisos del motor están en un paquete de evidencia con huella: cambiarlos exige una versión nueva y revisión humana.

## También se informa, sin cambiar el veredicto

Los 62 sitios de la comprobación; los 35 con el sondeo a 300 m o menos; solo el Maule; aceleración × 0,8 y × 1,25; agua 1 m más arriba y más abajo; peso del suelo ± 1 kN/m³; el conteo por sondeo y con «algún sondeo», comparable con #330; LPI > 15; y el AUC de la aceleración sola, para saber si el suelo aporta algo.

En la comprobación, los sitios 46 y 79 están a 126 m y tienen etiquetas opuestas. Se dejan los dos.

## Límites

- **«Sin manifestación en superficie» no es «no licuó».** Una capa profunda pudo licuar sin dejar señal. Parte de lo que cuente como falsa alarma puede no serlo.
- Casi todo es un solo terremoto: no permite hablar de toda la subducción, ni de Colombia.
- La mayoría de los sondeos se hizo después del sismo, con el suelo ya sacudido.
- Los sitios cercanos comparten geología; los intervalos los tratan como independientes y pueden quedar cortos.
- **No predice sismos ni reemplaza el estudio de suelos.** Rige la NSR-10.

## Regla de parada

Se corre una vez. Si un error del programa obliga a repetir, se corrige, se declara y se publican las dos corridas. Después, estos sitios quedan vistos: no sirven para confirmar una versión futura del motor.
