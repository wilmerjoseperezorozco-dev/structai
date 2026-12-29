# Resultado del censo de curvas nivel–caudal (EN25b)

Fecha: 2026-12-27. Reglas en el [preregistro](PREREGISTRO_CENSO_CURVAS_2026-12.md), publicado antes de leer los datos. Código:
`scripts/hidro/censo_curvas.py`; totales en `scripts/hidro/censo_curvas_resultados.json`.

## Veredictos

- **H1, CONFIRMADA.** En las 635 estaciones que no entraron en EN25, **37 de 145 evaluadas (26 %; IC97,5 18–34 %)** publican el caudal
  con una curva sin cambio detectable en 10 años o más. El umbral era 10 %.
- **H2, NO_EVALUABLE.** El método B, para ríos que cambian en horas, no pasó su compuerta: acertó 89 % (se exigía 90 %) y dio por antigua
  al 15 % de las curvas nuevas (tope 5 %). Sus cifras quedan en el JSON y no se usan.

## El país completo, con el método A

| Estaciones con caudal y nivel diario | 935 |
|---|---|
| Con caudal publicado desde 2023 | 371 |
| Evaluadas | 209 |
| Curva sin cambio en 5 años o más | 103 |
| **En 10 años o más** | **55 (26 %)** |
| En 15 años o más | 18 |
| En 20 años o más | 6 |

La muestra de EN25 daba 28 % y estimaba 56 estaciones; el censo cuenta 55. Es un piso: **162 activas (44 %) no se pudieron evaluar**, casi
todas porque el nivel medio diario no reproduce el caudal.

**Sensibilidad.** Si ninguna de esas 162 tuviera curva antigua, serían 55 de 371 (15 %; IC97,5 11–19 %), todavía sobre el umbral. En las 635
nuevas, 37 de 250 (15 %; 10,5–20,5 %).

## Exploratorio, sin veredicto

- **Nivel bajo que se corre.** En 27 de las 48 curvas antiguas con años suficientes, el nivel bajo anual cambió 30 cm o más desde que empezó
  la curva: subió en 16 y bajó en 11. Es motivo para revisar, no prueba de cambio del cauce: la lluvia de esos años hace lo mismo, y no hay
  grupo de comparación.
- **Red de crecientes de #1568.** De sus 470 estaciones se pudieron evaluar 112, y 19 usan una curva de 10 años o más.

## Comprobaciones

- Los dos controles pasan: Las Varas usa una curva de 2020 o antes y Las Flores una de 2022.
- Las 300 ya vistas dan lo mismo que en EN25 (64 evaluadas, 18 antiguas) leyendo la serie completa.
- Un segundo programa, escrito aparte con otra librería, dio los mismos conteos en todas las edades.
- **Error corregido.** El primer cruce con la red de crecientes usó un listado de todas las estaciones; se cambió por las 470. No toca H1 ni H2.

## Qué no dice

- **No son caudales falsos.** En un cauce estable una curva antigua puede seguir vigente. Falta saber si hubo aforos que la confirmaron, y no
  están en los archivos públicos revisados.
- La tolerancia es de 2 %: un ajuste menor no se detecta.
- **Aviso posterior (EN25c).** Con [datos horarios](RESULTADOS_CURVAS_HORARIAS.md), 18 de 39 años que el método A dio por distintos en una muestra de
  60 estaciones no eran un cambio. El método A acorta edades: estos conteos son un piso.
  [EN25d](RESULTADOS_VALIDACION_HORARIA.md) lo confirmó en otras 149 estaciones y estima 108 de 347.
- El intervalo trata a las evaluadas como muestra de un conjunto mayor. No cubre el posible sesgo de las 162 que no se evaluaron.
- No se publican códigos de estación.
