# ¿Qué falla primero si sube el nivel freático: la capacidad portante o la licuación?

Fecha: 2026-12-27. Ciclo DVT. Issue #432. **Análisis de sensibilidad con motores, no un pronóstico ni una medición de campo.**

**Exposición previa.** La base NGL ya se usó en #330 para comparar los métodos de licuación con lo observado. Para este preregistro solo se contaron
sondeos. No se ha calculado ningún efecto de subir el agua.

## Enmienda al issue, antes de medir

El issue comparaba zapatas de un conjunto con perfiles de licuación de otro. Dos conjuntos distintos no dicen qué modo manda. Aquí **los dos cálculos se hacen
en el mismo sondeo**. Además, que una zapata «deje de cumplir» depende del margen con que se diseñó, así que ese margen se fija abajo.

## Datos

Base NGL (DesignSafe PRJ-6435, doi:10.17603/ds2-cpfr-c782, ODC-BY 1.0). Sondeos con:

- SPT y nivel freático medido entre 0,5 y 3,0 m;
- 3 o más muestras con contenido de finos hasta 20 m;
- al menos una muestra SPT con finos entre 0,5 y 3,0 m de profundidad, toda la zona de apoyo sin evidencia de suelo plástico (IP > 7 o clasificación
  CL, CH, OL, OH o MH) y con menos de 50 % de finos.

La unidad es el sondeo y se remuestrea por **sitio**. Son suelos con agua somera de otros países, en su mayoría de Taiwán: **no son perfiles del Caribe.**

## Método

- **Agua:** la medida, y la medida menos 0,25; 0,5 y 1,0 m, sin pasar de la superficie. Escenarios sin fecha.
- **La densidad del suelo no cambia al subir el agua:** (N1)60 se corrige una sola vez, con el agua medida, y se mantiene.
- **Pesos unitarios:** 18 kN/m³ sobre el agua y 19 bajo ella, como en #330. Son hipótesis.
- **Capacidad portante:** `motor-geotecnia`, zapata cuadrada de 1,5 m a 1,0 m de profundidad, c = 0, φ = √(15,4·(N1)60) + 20° (Hatanaka y Uchida, 1996), con tope
  de 40° y la mediana de (N1)60 en la zona de apoyo. La carga se fija para FS = 3,0 con el agua medida. **Deja de cumplir** si FS baja de 2,5, el menor
  mínimo sin sismo de la tabla H.4.7-1 de la NSR-10.
- **Licuación:** `motor-licuacion` v2, amax = 0,16 g (Aa = 0,10 por Fa = 1,6 en perfil D) y Mw 7,0. Cada muestra representa hasta 1 m a cada lado; lo que quede sin
  dato no se evalúa. **Empeora** si sube de clase el índice LPI (0, 5 y 15).

## Hipótesis, con ascenso de 0,5 m

- **H1.** La capacidad última baja 10 % o más en más de la mitad de los sondeos.
- **H2.** La fracción de sondeos que empeora por licuación es mayor que la que deja de cumplir por capacidad portante.

IC97,5 por remuestreo de sitios (10.000). CONFIRMADA si el intervalo queda entero por encima de 50 % (H1) o de 0 (H2, diferencia pareada); NO_CONFIRMADA si queda entero
en el umbral o por debajo; si no, NO_CONCLUYENTE. Con menos de 30 sitios, NO_EVALUABLE.

**Predicción:** H1 pasa, porque sale casi directo de la fórmula. H2 no la sé.

Sensibilidad obligatoria: B = 1,0 y 2,5 m; amax = 0,25 g (perfil E); Mw 6,5 y 7,5; un sondeo por sitio; sin Taiwán; pesos 17 y 20 kN/m³.

## Qué no prueba

- No dice cuánto sube el agua en Barranquilla, Cartagena o Santa Marta, ni qué edificio va a fallar.
- No incluye asentamientos, subpresión, sal, ni cambios de amax por el agua más alta.
- La zapata es un caso tipo. En muchas arenas gobierna el asentamiento y no la capacidad.

## Aclaración, también antes de medir

El resumen de Hatanaka y Uchida (1996) da φ = √(20·N1) + 20°, para N1 entre 3,5 y 30. El 15,4 sale de pasar ese N, medido con cerca de 78 % de energía en Japón, a
60 % (20 × 60/78); el 78 % es una hipótesis que no se verificó en el texto completo. Se añade la forma con 20 a la sensibilidad.
