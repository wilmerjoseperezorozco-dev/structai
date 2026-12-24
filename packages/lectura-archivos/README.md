# Validar la lectura de SPT y DXF sin archivos propios (#1517)

Estado: **experimental y sin conectar al chat ni a la API.** Los lectores proponen datos; el ingeniero los confirma.

## La idea

No hace falta un archivo real para saber si un lector se equivoca. Hace falta conocer la respuesta. Hay cuatro formas de conocerla:

| Forma | Qué se hace | Qué encontró |
|---|---|---|
| Ida y vuelta | Se inventa un sondeo o una planta, se escribe el archivo y se lee | Base de las demás |
| Daños provocados | Se cambia el orden, los títulos, las unidades o un dígito. Debe salir igual o con aviso | Un eje sin rótulo borraba una luz |
| Dos programas distintos | La web escribe el DXF (TypeScript) y el lector lo abre (Python) | Mezclaba plantas de la misma hoja |
| Archivos ajenos con licencia abierta | Se leen sin haberlos visto al programar | Perdía 6 de 11 ejes en silencio |

La regla que se prueba siempre es la misma: **ningún valor equivocado sin aviso.**

## Un archivo se delata solo

- **SPT:** N debe ser la suma de los dos últimos tramos, y la profundidad debe crecer.
- **DXF:** las luces dibujadas deben coincidir con las cotas escritas. Así se descubre una unidad falsa: las 20 combinaciones de unidad falsa se detectaron cuando hay cotas.

## Resultado

- SPT: 1.300 tablas inventadas, 0 errores en silencio.
- DXF: 1.100 plantas inventadas, 0 errores en silencio después de corregir.
- Se rompieron los lectores a propósito en 17 puntos. Las pruebas detectaron 15. De los otros dos, uno era una prueba que copiaba la constante del lector (corregida) y el otro una condición sobrante (eliminada).
- Archivos ajenos: un sondeo real de Escocia (19 ensayos, 8 sin N, todos con cono) y cinco DXF. Se usan en local y no están en el repositorio.

## Lo que esto no demuestra

- Que lea bien los formatos de los laboratorios colombianos. Solo cubre las variaciones que se nos ocurrieron.
- Que atrape un N mal copiado cuando el informe no trae los golpes por tramo. Es indetectable, y el lector lo marca con `comprobable = False`.
- Que atrape una unidad falsa en un plano sin cotas. Por eso la unidad se confirma siempre.
- Que lea planos escaneados, columnas, vigas o refuerzo. Solo lee ejes y luces.

El siguiente paso es que cada archivo que suba un usuario y falle se convierta en un caso de prueba, sin sus datos.
