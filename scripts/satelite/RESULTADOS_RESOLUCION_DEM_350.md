# Resultados: susceptibilidad andina con relieve a 30 m frente a 90 m (#350, fase 1), 2026-11-28

Se ejecutó según [`PROTOCOLO_RESOLUCION_DEM_350.md`](PROTOCOLO_RESOLUCION_DEM_350.md), publicado en #350 antes de calcular
las variables a 30 m. Scripts: `dem30_variables.py` y `resolucion_dem_350.py`; cifras en `resolucion_dem_350.json`.

## Respuesta corta

**No.** Con estas variables y este inventario, el relieve a 30 m **no mejora** la susceptibilidad en los Andes. En el
modelo principal (G1) incluso la **empeora levemente**: el AUC andino pasa de 0,667 a 0,658 (Δ = −0,009, IC95 %
[−0,014; −0,003]). R1 **no se cumple**.

## Datos

| Elemento | Valor |
|---|---|
| Teselas Copernicus GLO-30 descargadas | 64 (2,45 GB; Caribe, Andina y Pacífica), en `dev\descargas\copernicus_dem_30m`, sin versionar |
| Puntos pareados | **24 526** (8 424 presencias), todos los de los 18 departamentos evaluables de esas regiones |
| Departamentos andinos | 11 |
| Correlación de la pendiente 30 m frente a 90 m | 0,861 |
| Pendiente a 30 m, comparada con 90 m | 1,29 veces la de 90 m (mediana): se ven pendientes locales más fuertes |

## R1 (confirmatoria): G1, departamentos andinos dejados fuera

| | AUC 90 m | AUC 30 m | Δ (30 − 90) | IC95 % | p |
|---|---:|---:|---:|---|---:|
| **G1, Andina** | 0,667 | 0,658 | **−0,009** | [−0,014; −0,003] | 0,003 |

- **No se cumple:** el límite inferior es negativo.
- El cambio es **estadísticamente** distinto de 0, pero en la dirección contraria a la esperada.
- La mediana de los departamentos andinos baja de 0,670 a 0,613. En buena parte se debe a Bogotá, que cae −0,158 con
  solo 25 presencias.

## Descriptivos

| Modelo y región | AUC 90 m | AUC 30 m | Δ | IC95 % |
|---|---:|---:|---:|---|
| B0 (logística), Andina | 0,618 | 0,622 | +0,003 | [−0,002; +0,009] |
| G1, Caribe | 0,757 | 0,735 | −0,022 | [−0,033; −0,005] |
| G1, Pacífica | 0,840 | 0,837 | −0,003 | [−0,008; +0,006] |

**Por departamento andino (G1):**
- 3 de 11 mejoran: Huila +0,015, Tolima +0,004 y Cundinamarca +0,002.
- 8 empeoran: Bogotá −0,158, Risaralda −0,057, Quindío −0,032, Santander −0,015, Boyacá −0,006, Antioquia −0,005,
  Caldas −0,004 y Norte de Santander −0,003.
- Ningún departamento pasa de "malo" a "aceptable": Cundinamarca sigue en 0,56.
- La tabla completa está en el JSON.

## Por qué no mejora: explicaciones posibles, no probadas

1. **El DSM a 30 m ve el bosque.** El 57–74 % de los puntos andinos tiene cobertura arbórea (WorldCover). Copernicus
   es un modelo de **superficie**: a 30 m, la "pendiente" incluye bordes de dosel y claros. Promediar a 90 m suaviza
   ese ruido. Es la limitación 1 del preregistro.
2. **La ubicación del SIMMA.** Si los puntos del inventario tienen errores de cientos de metros, el píxel de 30 m del
   punto no es la ladera que falló. A 90 m, el promedio cubre mejor esa incertidumbre. Es la limitación 2.
3. **La escala del proceso.** Los deslizamientos dependen de la ladera completa: su forma, su longitud y el área que
   le drena. La pendiente de un solo píxel de 30 m es más local que eso.
4. **Lo que limita no es el relieve.** En #349, la importancia por permutación mostró que la geología pesa más que la
   pendiente. Con geología a 1:1 000 000 y lluvia municipal, afinar solo el relieve no alcanza.

## Qué significa para StructAI

- **Mejora:** para la susceptibilidad regional, **no vale la pena** pasar a 30 m con este diseño. Se mantiene 90 m,
  que además es más liviano.
- **El cuello de botella está en otro lado:**
  - **geología más fina** (planchas 1:100 000 del SGC, con la restricción de licencia de #332);
  - **un DEM de terreno** (DTM, sin bosque ni edificios). En Colombia los hay solo por zonas, a partir de LiDAR;
  - **variables de ladera** en lugar de píxel: pendiente media de la ladera, área aportante y distancia a cauces;
  - **lluvia detonante con fecha**, que el SIMMA no trae.
- **Las fases 2 a 4** (HAND para V1, sesgo de reporte e índice vial) **siguen pendientes**. El HAND es otra variable
  (altura sobre el cauce, no pendiente), así que este resultado no la anticipa. Pero la limitación 1, la del bosque,
  le aplica igual.

## Limitaciones

Son las del preregistro:
- sesgo del DSM;
- error de ubicación del SIMMA;
- resto de las variables a escala nacional;
- no es un mapa de amenaza.

Además, la muestra de esta fase **excluye la Orinoquía y la Amazonía**. Los AUC andinos a 90 m (0,667) son parecidos,
pero no idénticos, a los de #349 (0,657 de mediana), porque el modelo se entrena sin esas dos regiones.

## Avisos

Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under
COPERNICUS by the European Union and ESA; all rights reserved.

- SIMMA y Mapa Geológico V2023: © SGC, uso local (#332).
- WorldCover: © ESA 2021, CC BY 4.0.
- Lluvia: CHIRPS.
