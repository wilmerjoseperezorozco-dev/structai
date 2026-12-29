# Piloto de delineación y cobertura del relieve · #156

Se delinearon 26 estaciones y se calcularon 52 máscaras de cuenca, una por estación y ventana. Siete estaciones cumplen el criterio de cobertura interna y estabilidad geométrica. La identificación del cauce queda pendiente de contraste independiente.

| Área hidrográfica IDEAM | Estaciones | Candidatas con cobertura interna |
|---|---:|---:|
| Amazonas | 11 | 3 |
| Orinoco | 6 | 2 |
| Pacífico | 6 | 0 |
| Caribe | 2 | 1 |
| Magdalena–Cauca | 1 | 1 |
| **Total** | **26** | **7** |

Hay 19 estaciones que no cumplen algún criterio. Los motivos se pueden sumar en una estación. En 17 hubo proximidad a borde o NoData en al menos una ventana, en 16 el área difirió más del 5 % y en una el área quedó por debajo de 5 km². Nueve todavía quedaron cerca de borde o NoData en la ventana mayor.

## Qué se observó

- La ventana grande recuperó área en algunas estaciones pero no bastó para validar la cobertura. En la estación pacífica `0054097010`, el área modelada pasó de aproximadamente 1.822 a 6.782 km² y siguió cerca de borde o NoData. Las dos cifras describen el cálculo sobre ventanas finitas.
- Las siete candidatas cambiaron menos del 0,6 % de área entre ventanas. El desplazamiento del punto de salida en la ventana grande quedó entre 1.430 y 1.496 m. Las siete salidas seleccionadas están cerca del máximo permitido de 1.500 m. Un cambio a un cauce vecino puede pasar el criterio geométrico y debe descartarse por separado.
- Se verificó que las 26 geometrías de la ventana grande fuesen válidas, y que el número de celdas de cada máscara coincidiera con la acumulación y con su registro de resultados. La vista GeoJSON está generalizada a 0,001°. El área tabulada se calcula sobre la máscara original, en km².

## Método y alcance

[Criterios registrados antes de calcular](https://github.com/wilmerjoseperezorozco-dev/structai/issues/156#issuecomment-7464267028). Se usaron dos ventanas con radios nominales de 40 y 80 km alrededor de cada estación. Los datos del DSM Copernicus GLO-30 se agregaron por promedio a una rejilla de 3 segundos de arco. Se rellenaron depresiones con [Priority-Flood](https://doi.org/10.1016/j.cageo.2013.04.024), con borde y huecos abiertos, y se usó D8 de descenso máximo. En zonas planas, la dirección sigue el padre del relleno. Se eligió la celda de máxima acumulación a una distancia de hasta 1.500 m. El área se integró ponderando la latitud de cada celda.

La etiqueta de candidata exige área de al menos 5 km² en ambas ventanas, ausencia de celdas cerca de borde o NoData, diferencia de área de hasta 5 % y estabilidad de la salida dentro de dos celdas por eje. Un DSM de superficie puede contener influencia de vegetación, infraestructura y superficies planas. La cobertura geométrica no confirma que el cauce que drena a la salida sea el de la estación. El piloto no añade todavía cuencas al conjunto de calibración.

## Siguiente investigación

Auditar las siete salidas con una hidrografía independiente, el nombre de la corriente y el área de drenaje oficial donde exista. Comparar el máximo de acumulación a 1.500 m contra una alternativa que primero restringe el ajuste al cauce identificado y usa radios de 0, 500 y 1.500 m como sensibilidad. Antes de correr, fijar cómo contar un salto de cauce y la tolerancia de área contra la referencia. Esto permitirá medir el error de identificación del cauce por separado del efecto de cobertura del relieve y decidir qué estaciones incorporar a [#537](https://github.com/wilmerjoseperezorozco-dev/structai/issues/537).

## Reproducción

El [Catálogo Nacional de Estaciones del IDEAM](https://www.datos.gov.co/d/hp9r-jxuu) indica licencia CC BY-SA 4.0 en sus metadatos. El CSV de trabajo contiene los códigos del cruce de #156, un registro por código, con longitud, latitud, área hidrográfica y el campo `revision_catalogo` igual a `Campos disponibles` cuando hay coordenadas válidas, corriente y subzona. SHA-256 de esa instantánea de trabajo: `e7f13ae3dc5f951170771620fd3f2a26f95588e9b2324b8ba7d3d09bfceb1927`. Los códigos de las 26 estaciones quedan en los resultados.

Con el catálogo y las 64 teselas locales disponibles, ejecutar desde la raíz:

```sh
python scripts/hidro/delinear_cuencas_156.py --catalogo catalogo_depurado.csv --teselas ruta/teselas --resultados resultados.json --mascaras mascaras
python scripts/hidro/exportar_cuencas_156.py resultados.json mascaras cuencas_r80.geojson
```

Entorno usado: Python 3.12.10, Rasterio 1.5.2, NumPy 2.5.5, SciPy 1.18.1, Shapely 2.2.0 y Node.js 24.19.0. Las teselas originales y las máscaras intermedias quedan en almacenamiento local.

> produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved

[Ficha de Copernicus](https://doi.org/10.5270/ESA-c5d3d65)

## Verificación de cauce y admisión a #537

Se fijó la [regla antes de repetir el ajuste](https://github.com/wilmerjoseperezorozco-dev/structai/issues/156#issuecomment-7465020471). Radio cero usa la celda de la estación. En 500 y 1.500 m se usa la celda de mayor acumulación en el radio. La red más próxima se identifica sin filtrar por el nombre IDEAM, con tolerancia de 150 m. Un nombre distinto o ausente a menos de 50 m de diferencia deja la identificación ambigua. Para admitir, se exige identificación en los tres radios, continuidad del tramo a 500 y 1.500 m, cobertura y área mínima en esas dos máscaras, y `|A500 − A1500| / A1500 < 0,10`.

El IGAC 1:25.000 no completó todas sus capas para ninguna estación. Se registró la [fuente alternativa antes del contraste](https://github.com/wilmerjoseperezorozco-dev/structai/issues/156#issuecomment-7465072879). El resultado de admisión usa [drenaje sencillo](https://srvags.sgc.gov.co/arcprod/rest/services/Hosted/CartografiaBase/FeatureServer/3) y [drenaje doble](https://srvags.sgc.gov.co/arcprod/rest/services/Hosted/CartografiaBase/FeatureServer/5) de la cartografía 1:100.000 publicada por el SGC. Las geometrías se consultaron en memoria y no se distribuyen. Las áreas de 1.500 m reprodujeron las siete del piloto original.

| Estación | IDEAM | Red a 0 m | Red a 500 m | Red a 1.500 m | Variación 500–1.500 m | Admisión |
|---|---|---|---|---|---:|---|
| `0011027030` | ATRATO | RÍO ATRATO | RÍO ATRATO | RÍO ATRATO | 2,27 % | Sí |
| `0021057020` | BEDON | Río Bedón | Sin geometría a 150 m | Río Bedón | 8,53 % | Pendiente |
| `0035197030` | UNETE | Río Unete | Tramo sin nombre (ambiguo) | RÍO UNETE | 0,57 % | Pendiente |
| `0035197040` | CHARTE | RÍO CHARTE | RÍO CHARTE | Tramo sin nombre (ambiguo) | 1,35 % | Pendiente |
| `0046037010` | ESMERALDA | Sin geometría a 150 m | Sin geometría a 150 m | Tramo sin nombre (sin nombre) | 99,08 % | Pendiente |
| `0047017070` | PUTUMAYO | RÍO PUTUMAYO | RÍO PUTUMAYO | RÍO PUTUMAYO | 7,48 % | Sí |
| `0047017150` | GUINEO | RÍO GUINEO | RÍO GUINEO | Sin geometría a 150 m | 98,68 % | Pendiente |

**Cumplen Atrato y Putumayo.** Atrato pasa de 194,63 a 199,16 km² entre 500 y 1.500 m. Putumayo pasa de 474,19 a 512,51 km². La celda sin ajuste de Putumayo produce apenas 0,03 km², aun cuando el nombre cartográfico coincide. Ese resultado muestra que nombrar el cauce y conectar la celda al drenaje son verificaciones distintas. Los dos códigos pueden pasar a la preparación de #537 con esa salvedad. El conjunto de calibración todavía no cambia.

Bedón, Unete y Charte pasan el filtro de área, pero les falta identificación inequívoca o continuidad en uno de los radios. Esmeralda y Guineo fallan además por diferencias de área superiores al 98 %. En Guineo, el intento parcial del IGAC identificó una geometría ambigua a radio cero y no recuperó una identificación inequívoca para los otros radios. La estación queda pendiente en ambas referencias.

## Diagnóstico de las 19 exclusiones originales

Se volvieron a contrastar las máscaras originales contra el límite exterior de cada ventana y contra los huecos internos del relieve. Los pares de la tabla cuentan celdas próximas al borde exterior **/ NoData interno**. Una misma celda puede aparecer en ambos conteos. En las 38 máscaras la unión de los dos conteos reproduce exactamente el filtro original.

| Estación | Área hidrográfica | Área 40 km (km²) | Área 80 km (km²) | Celdas 40 km borde / NoData | Celdas 80 km borde / NoData | Motivo original |
|---|---|---:|---:|---:|---:|---|
| `0011077010` | Caribe | 2084,5 | 7999,5 | 585 / 315 | 368 / 595 | Borde o NoData, Área inestable |
| `0035097090` | Orinoco | 493,7 | 1147,0 | 93 / 0 | 264 / 0 | Borde o NoData, Área inestable |
| `0035217010` | Orinoco | 887,2 | 1105,0 | 443 / 0 | 0 / 0 | Borde o NoData, Área inestable |
| `0035217030` | Orinoco | 940,0 | 1059,3 | 161 / 0 | 0 / 0 | Borde o NoData, Área inestable |
| `0035217060` | Orinoco | 1357,1 | 1403,1 | 460 / 0 | 0 / 0 | Borde o NoData |
| `0044017110` | Amazonas | 1152,7 | 4037,2 | 570 / 0 | 917 / 0 | Borde o NoData, Área inestable |
| `0044037050` | Amazonas | 1024,4 | 1572,2 | 442 / 0 | 0 / 0 | Borde o NoData, Área inestable |
| `0044037090` | Amazonas | 1,5 | 1,4 | 0 / 0 | 0 / 0 | Área <5 km² |
| `0044037100` | Amazonas | 538,3 | 650,0 | 299 / 0 | 0 / 0 | Borde o NoData, Área inestable |
| `0046017010` | Amazonas | 1136,4 | 3100,1 | 495 / 0 | 830 / 0 | Borde o NoData, Área inestable |
| `0046037060` | Amazonas | 1412,1 | 2504,5 | 743 / 0 | 0 / 0 | Borde o NoData, Área inestable |
| `0047017080` | Amazonas | 243,9 | 458,5 | 0 / 0 | 0 / 0 | Área inestable |
| `0047017160` | Amazonas | 1494,9 | 3486,5 | 1397 / 0 | 157 / 0 | Borde o NoData, Área inestable |
| `0054017030` | Pacifico | 528,2 | 1790,4 | 76 / 124 | 482 / 754 | Borde o NoData, Área inestable |
| `0054027020` | Pacifico | 579,5 | 605,3 | 102 / 176 | 0 / 0 | Borde o NoData |
| `0054027030` | Pacifico | 1347,8 | 4037,0 | 595 / 710 | 729 / 1148 | Borde o NoData, Área inestable |
| `0054027040` | Pacifico | 1215,1 | 1832,1 | 381 / 0 | 0 / 0 | Borde o NoData, Área inestable |
| `0054057010` | Pacifico | 2175,8 | 7177,7 | 1116 / 1338 | 898 / 1433 | Borde o NoData, Área inestable |
| `0054097010` | Pacifico | 1821,8 | 6782,3 | 550 / 709 | 835 / 1037 | Borde o NoData, Área inestable |

**Pacífico, 0 de 6.** Las seis delineaciones llegan a la franja exterior de 40 km. Cuatro siguen cerca de borde y NoData internos a 80 km. Las otras dos se despejan al ampliar. La estación `0054027020` cambia de 579,5 a 605,3 km² y falla por el borde de la ventana pequeña. La `0054027040` pasa de 1.215,1 a 1.832,1 km² y falla además por el cambio de área. El tamaño de ventana y la continuidad del mosaico tienen un efecto observado en el Pacífico. Como la resolución fue la misma en ambas pruebas, esta corrida no estima el efecto de la resolución.

En el conjunto de 19 exclusiones, ocho casos dejaron atrás borde y NoData al ampliar la ventana. A 80 km quedaron nueve cerca del borde, cinco también cerca de NoData interno. De los otros dos casos sin borde ni NoData en ambas ventanas, uno resultó menor de 5 km² y otro tuvo un área inestable. Para separar ventana y resolución en el Pacífico, conviene primero garantizar un mosaico continuo con margen aguas arriba. Después se puede repetir en la misma extensión con rejillas de 1 y 3 segundos de arco.

### Reproducción del contraste y del diagnóstico

```sh
python scripts/hidro/verificar_cauces_156.py --catalogo catalogo_depurado.csv --teselas ruta/teselas --piloto resultados.json --red sgc --salida verificacion_sgc.json
python scripts/hidro/diagnosticar_exclusiones_156.py --catalogo catalogo_depurado.csv --teselas ruta/teselas --piloto resultados.json --mascaras mascaras --salida exclusiones.json
```

## Lote congelado para la evaluación de Q10

La [decisión de #537](https://github.com/wilmerjoseperezorozco-dev/structai/issues/537#issuecomment-7466018083) congela solo Atrato (`0011027030`) y Putumayo (`0047017070`) de este lote. El manifiesto `lote_q10_537_congelado.json` conserva ambas áreas ajustadas, las cinco exclusiones y la advertencia de 0,03 km² para la celda Putumayo sin ajuste. El conjunto original de #537 queda como estaba hasta preparar predictores compatibles para la evaluación.

## Pacífico · mosaico completo y resolución 1″ frente a 3″

Se aplicó el [protocolo de las seis estaciones](https://github.com/wilmerjoseperezorozco-dev/structai/issues/156#issuecomment-7466018382) y el [método de homologación fijado antes de correr](https://github.com/wilmerjoseperezorozco-dev/structai/issues/156#issuecomment-7466034953). Todas las teselas necesarias estaban en disco. Se reensamblaron por transformada nativa en cada ventana y se agregaron bloques completos de 3 × 3. Se hizo una pasada de flujo por resolución y estación. En la rejilla fina, las dos máscaras salen del mismo grafo D8.

**Corrección del diagnóstico anterior.** En las seis ventanas de 80 km, los 3.459 a 3.462 píxeles NoData de cada mosaico previo estaban todos en la última fila o columna. La etiqueta anterior podía contar estos píxeles del perímetro como NoData en la matriz. La reconstrucción dejó cero NoData tanto a 1″ como a 3″ en las seis ventanas. Esto identifica un efecto del ensamblaje del ráster en el perímetro. El contacto de la cuenca con el límite exterior se mide por separado y sigue presente en cuatro estaciones.

| Estación | Área 3″ (km²) | Área 1″ libre (km²) | Área 1″ homologada (km²) | Diferencia libre | Diferencia homologada | Decisión |
|---|---:|---:|---:|---:|---:|---|
| `0054017030` | 1791,08 | 1788,47 | 1788,49 | 0,15 % | 0,14 % | Borde exterior |
| `0054027020` | 604,00 | 604,83 | 604,81 | 0,14 % | 0,13 % | Recuperable |
| `0054027030` | 4049,54 | 4041,19 | 0,30 | 0,21 % | 1360914,01 % | Borde y salida no homologada |
| `0054027040` | 1838,30 | 1837,59 | 1837,54 | 0,04 % | 0,04 % | Recuperable |
| `0054057010` | 7194,14 | 7192,15 | 0,46 | 0,03 % | 1566319,09 % | Borde y salida no homologada |
| `0054097010` | 6788,97 | 6793,44 | 6793,38 | 0,07 % | 0,06 % | Borde exterior |

Las cuatro restantes requieren ampliar la extensión real aguas arriba aunque el mosaico actual esté completo. Dos muestran además un cambio de tramo: las áreas libres son parecidas, pero el ajuste fino cae en un tramo distinto al de la celda gruesa. La comparación con una salida homologada detecta el problema. Las dos recuperables son aptas geométricamente para revisar el cauce de manera independiente antes de evaluar Q10.

Para Claude: conservar el lote de #537 como conjunto separado. Priorizar la revisión cartográfica de las dos recuperables del Pacífico. Para las cuatro con borde, ampliar por cobertura aguas arriba y decidir el punto de salida contra una red independiente antes de volver a comparar resoluciones.

```sh
python scripts/hidro/comparar_pacifico_156.py --catalogo catalogo_depurado.csv --teselas ruta/teselas --salida pacifico_resolucion_156.json
```

## Pacífico · verificación cartográfica y ampliación dirigida

Se aplicó el [protocolo registrado en #156](https://github.com/wilmerjoseperezorozco-dev/structai/issues/156#issuecomment-7466322526). La referencia independiente es la cartografía de drenajes sencillos y dobles a 1:100.000 del SGC. Los nombres se comparan con la corriente IDEAM y se usa el mismo criterio de área y conexión de los ajustes de 500 y 1.500 m de la fase anterior.

| Estación | Corriente IDEAM | Red a 0 m | Red a 500 m | Red a 1.500 m | Variación de área | Admisión |
|---|---|---|---|---|---:|---|
| `0054027020` | CONDOTO | RÍO CONDOTO | Quebrada Casa Vieja | RÍO CONDOTO | 0,51 % | No |
| `0054027040` | TAMANA | RÍO TAMANÁ | RÍO TAMANÁ | RÍO TAMANÁ | 0,11 % | Sí |

Condoto ilustra el riesgo del ajuste libre. El área cambia menos del 1 %, pero el radio de 500 m conduce a la quebrada Casa Vieja. Las salidas geométricas del ensayo de resolución sí coinciden con Condoto. El salto entre radios basta para excluirlo con el criterio fijado.

Las cuatro estaciones del San Juan se probaron con 80 km adicionales al este. La última también tuvo 40 km adicionales al norte por contacto de la máscara original. La salida gruesa fue fijada en la ventana previa sobre un punto identificado como San Juan. Para la resolución nativa se restringió el ajuste a la huella de esa misma celda y a la corriente oficial. Se usaron exclusivamente teselas locales.

| Estación | Área fija a 80 km (km²) | Área ampliada 3″ (km²) | Área ampliada 1″ (km²) | Diferencia | Resultado |
|---|---:|---:|---:|---:|---|
| `0054017030` | 1791,08 | 2024,58 | 2018,49 | 0,30 % | Recuperable |
| `0054027030` | 4049,54 | 5292,82 | 0,30 | ≥100 % | Diferencia ≥10 % y área fina <5 km² |
| `0054057010` | 7193,67 | 8984,85 | 0,03 | ≥100 % | Borde y diferencia ≥10 % |
| `0054097010` | 6788,97 | 11655,01 | 0,02 | ≥100 % | Borde y diferencia ≥10 % |

Las cuatro parejas homologadas se localizaron en el mismo objeto cartográfico del San Juan (capa 5, objeto 2836). Una conserva el área con ambas resoluciones. En las otras tres, D8 nativo solo entrega entre 0,02 y 0,30 km² en la celda fijada, aunque el cauce cartográfico coincide. En dos también persiste el borde en la rejilla gruesa. Quedan pendientes de verificar el drenaje a escala fina sobre la superficie del río y el margen de la ventana. La comparación no demuestra que la rejilla gruesa represente un área verdadera.

El manifiesto con Atrato y Putumayo permanece [congelado en a581ad6](https://github.com/wilmerjoseperezorozco-dev/structai/blob/a581ad6c517a49f82599d94ee38625757f4b84bd/data/hidro/delineacion_156/lote_q10_537_congelado.json).
Estaciones de la verificación cartográfica habilitadas para una enmienda separada: 0054027040. Las métricas base no se volvieron a calcular.
La [enmienda de Tamaná del 6 de diciembre de 2026](https://github.com/wilmerjoseperezorozco-dev/structai/issues/537#issuecomment-7466384587) conserva la advertencia de que la celda sin ajuste acumula 0,017 km². En #537 se informará como caso descriptivo.

```sh
python scripts/hidro/validar_ampliacion_pacifico_156.py --catalogo catalogo_depurado.csv --teselas ruta/teselas --salida pacifico_ampliacion_156.json
```
