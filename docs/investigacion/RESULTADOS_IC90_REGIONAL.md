# El intervalo del 90 % falla en el Caribe, y la causa son cuencas mal delineadas (#1566)

Preregistro y enmienda: [`PREREGISTRO_IC90_REGIONAL_2026-12.md`](PREREGISTRO_IC90_REGIONAL_2026-12.md). El preregistro se subió antes de
calcular (commit b83a9709) y la enmienda antes de depurar (commit c708be96).

> **Corregido después (#1568):** con las áreas corregidas, el valor central casi no cambia; el 15 % de abajo venía de quitar cuencas. Ver
> [`RESULTADOS_CUENCAS_NACIONALES.md`](RESULTADOS_CUENCAS_NACIONALES.md).

## Resumen

1. **Lo preregistrado se cumple.** A 10 años el intervalo nacional cubre 74,6 % en el Caribe, no 90 %. Un intervalo que
   mezcla región y país (C) llega a 88,1 %, y según el criterio sería el ganador.
2. **No se debe adoptar.** El fallo no viene del Caribe sino de los datos: **en 48 de las 257 cuencas de #151 sale más agua de la que llueve**,
   35 de ellas en el Caribe, la mayoría por un área mal medida. Ensanchar el intervalo habría tapado el error.
3. **Afecta al motor en producción.** Sin esas cuencas, el valor central a 10 años baja 15 % y el límite superior pasa de 25,3 a 3,8
   veces el valor central.

## Parte preregistrada (T = 10 años, 257 estaciones)

Control del instrumento: la cobertura nacional reproduce las cinco cifras de #855.

| Región | n | N, el de hoy | R, solo la región | C, región + país |
|---|---:|---:|---:|---:|
| Andina | 152 | 90,1 % [84; 96] | 89,5 % | 89,5 % |
| Caribe | 59 | **74,6 % [62; 89]** | 91,5 % | 88,1 % |
| Pacífica | 35 | 97,1 % [93; 100] | 94,3 % | 97,1 % |
| Orinoquía (no decide) | 11 | 100 % | 100 % (todo con respaldo nacional) | 100 % |

Entre corchetes, IC 95 % por bloques. Todos tienen menos de 30 bloques por región, así que son poco fiables.

- **H1 confirmada**, por poco margen: el límite superior del IC es 89 %, y el tope fijado era 90 %.
- **H2 confirmada**: C cubre al menos 85 % en las tres regiones.
- **H3 no confirmada**: C es más angosto que R en el Caribe y la Pacífica, pero en la Andina es más ancho (3,87 frente a 3,44).

## Por qué falla (enmienda 1, posterior a los datos)

Las 15 fallas del Caribe son por arriba: ríos que llevan más de 25 veces lo estimado. Sus «cuencas» explican la razón. Hay estaciones del
Magdalena con 9, 14 y 83 km², y del Sinú con 8 y 12 km². El ajuste a la red tomó un cauce vecino, o el terreno se cortó por
departamentos y la cuenca perdió todo lo de aguas arriba.

La prueba no usa las crecientes: la escorrentía media no puede superar a la lluvia (margen de 20 %).

| | Andina | Caribe | Pacífica | Orinoquía | Total |
|---|---:|---:|---:|---:|---:|
| Estaciones | 152 | 59 | 35 | 11 | 257 |
| No cuadra con la lluvia (margen 1,2) | 9 | **35** | 3 | 1 | **48** |
| Con margen 1,0 / 1,5 | 14 / 7 | 36 / 35 | 5 / 0 | 1 / 0 | 56 / 42 |

Qué pasa al quitarlas:

| | Con las 257 | Con las 209 restantes |
|---|---:|---:|
| Caudal específico a 10 años (m³/s por km²) | 0,427 | 0,364 |
| Límite inferior ÷ valor central | 0,18 | 0,20 |
| Límite superior ÷ valor central | **25,3** | **3,8** |
| Factor de error típico, nacional | 1,81 | 1,60 |
| Factor de error típico, Caribe | 3,64 | 2,07 |
| Cobertura de N en el Caribe | 74,6 % (n = 59) | 87,5 % (n = 24) |

**Mis predicciones de la enmienda.** E1 falló: esperaba entre 20 y 40 cuencas y son 48. E2 acertó en la cifra, pero con 24
estaciones el Caribe ya no decide. E3 acertó en el límite superior y falló en parte en el valor central: baja entre 13 y 20 % según el
periodo, y yo esperaba menos de 15 % en todos. E4: con el margen de 1,2, M2 sigue sin superar a B0 (−0,078 [−0,130; +0,008]), pero
con margen 1,0 sí lo supera (−0,090 [−0,135; −0,002]). Esa conclusión de #151 queda en duda.

## Contraste externo: CAMELS-COL

Hecho después de lo anterior, con las cuencas que trazó otro equipo (Jimenez et al., CC BY 4.0,
[doi:10.5281/zenodo.23598410](https://doi.org/10.5281/zenodo.23598410)). Coinciden 138 de las 257 estaciones, solo 8 del Caribe.

- 104 de 138 áreas difieren menos de 25 %, y la mediana de los cocientes es 1,02.
- **21 difieren por más de un factor de 2.** De ellas, 9 las detecta la prueba de la lluvia y 12 no: casi todas son áreas nuestras demasiado
  **grandes**, porque el ajuste saltó de una quebrada al río vecino.
- **La prueba también da falsas alarmas.** De las 12 cuencas señaladas que se pueden comparar, 9 tienen el área mal y 3 la tienen bien
  (cociente entre 0,88 y 1,08). En esas tres la escorrentía está entre 1,2 y 1,4 veces la lluvia: falla la lluvia, no el área.

Tabla: `scripts/hidro/contraste_camels_col.csv`. CAMELS-COL tampoco es la verdad: su artículo sigue en revisión.

## Qué queda en duda

Todo lo que usó `cuencas_estaciones.csv` como dato. **Hay que repetirlo con cuencas corregidas** antes de volver a citarlo:

- la regionalización de #151 y las constantes del motor `caudal_regional`;
- «el modelo no se transfiere al Caribe, error de factor 3» (no estacionariedad): puede ser en buena parte este mismo error;
- el rescate por pendiente (#602), el régimen térmico y la pendiente del cauce.

## Límites

- La prueba solo detecta áreas demasiado **pequeñas**. Una cuenca mal medida por un factor de 2, o demasiado grande, puede pasar. Las 209
  restantes no están verificadas: ver el contraste externo.
- Un trasvase también puede dar más escorrentía que lluvia sin que el área esté mal, y la lluvia satelital puede quedarse corta en
  zonas muy húmedas. Por eso los casos cercanos al margen (Pacífica) son menos seguros que los del Magdalena.
- La depuración es posterior a los datos: sirve para diagnosticar, no para fijar las constantes nuevas.

## Qué cambia

- El motor advierte del problema en las cuatro regiones, a través del registro de reglas. **Sus constantes no se tocan**: están atadas al paquete de
  evidencia y exigen una versión nueva con revisión humana (#1562).
- `contrato_motor.balance_hidrico.area_incompatible` queda como guarda para cualquier cuenca delineada.
- El intervalo C no se adopta.

Código: `scripts/hidro/ic90_regional.py` y `scripts/hidro/areas_incompatibles.py`. Lista por estación: `scripts/hidro/areas_incompatibles.csv`.
