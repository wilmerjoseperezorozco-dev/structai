# Preregistro: intervalo del caudal mínimo Q95 en ríos sin aforo (2026-12-29)

Se sube **antes de leer el caudal diario de las estaciones de comprobación**. Programa y constantes congelados: `scripts/hidro/caudal_minimo.py` y `caudal_minimo_constantes.json`.

## Qué se estima

Q95: caudal medio diario que el río supera el 95 % de los días. Con área (A), lluvia anual (P) y lluvia media de los tres meses más secos (P3, no tienen que ser seguidos):

    ln Q95 = −13,396 + 0,997 ln A + 0,598 ln P + 0,918 ln P3        (km², mm/año, mm/mes → m³/s)

Que P3 mejora frente a la lluvia anual ya se confirmó ([`RESULTADOS_BALANCE_HIDRICO.md`](RESULTADOS_BALANCE_HIDRICO.md), H3). **Lo que falta comprobar es el intervalo.** Aquí no se busca otra fórmula.

## Calibración: 288 cuencas ya abiertas

CAMELS-COL (Jimenez y otros, CC BY 4.0, [doi:10.5281/zenodo.23598410](https://doi.org/10.5281/zenodo.23598410)), entre 5 y 20.000 km², con 10 años o más y escorrentía posible. La tabla derivada está en `caudal_minimo_calibracion.csv`.

- **Intervalo del 90 %:** residuos ciegos (cada cuenca se estima sin las de su río ni las de menos de 50 km), con la corrección por tamaño de muestra. Hay dos clases: **P3 menor de 50 mm/mes** (49 cuencas) y el resto (239).
  El corte se escogió en estas cuencas porque un solo intervalo cubría 79 % en el Caribe.
- Nueve cuencas dan menos del 10 % de lo que llueve. No entran al ajuste, pero **sí al intervalo**: quien consulta no sabe si es su caso.

| Límites frente al valor central | Inferior | Superior |
|---|---:|---:|
| P3 < 50 mm/mes | ÷ 11,9 | × 4,3 |
| P3 ≥ 50 mm/mes | ÷ 5,0 | × 2,3 |

## Comprobación: 182 estaciones no usadas

Son las estaciones del IDEAM con área revisada que **no están en CAMELS-COL**, dentro del dominio de la calibración (21 quedan por fuera). De ellas se conocían las crecientes, el caudal medio y la edad de la curva nivel–caudal. **Su caudal mínimo no se ha calculado.**
Área: HydroSHEDS. Lluvia: CHIRPS v3, repartida por meses con la lluvia municipal (`lluvia_mensual_cuencas.py`). Se contrastó con la de 343 cuencas conocidas: correlación 0,96 en los meses secos y diferencia típica de 17 %.

Se quitan solo las que tengan menos de 10 años de 330 días o un área imposible (escorrentía mayor de 1,2 veces la lluvia). **Un río que se seca (Q95 = 0) y uno con falta de agua se quedan y cuentan como falla.**

## Hipótesis

- **H1.** El intervalo cubre entre 85 y 97 % del total.
- **H2.** Cubre al menos 80 % en cada grupo con 30 estaciones o más: región (Andina, Caribe, Pacífica) y tercios de área, lluvia anual y meses secos.
- **H3.** El error absoluto en logaritmo es menor que con área y lluvia anual (IC 95 % por bloques de 1° bajo 0).

**Potencia.** Si el intervalo cubre 90 % en todas partes, H1 y H2 pasan juntas el 81 % de las veces; si cubre 84 %, el 22 %; si cubre 80 %, el 5 %.

**Predicción:** H1 pasa. H2 es la dudosa: el grupo que más puede fallar es el Caribe o el tercio más seco.

## Qué decide

| Resultado | Consecuencia |
|---|---|
| H1 y H2 | Se propone el motor con ese intervalo, en estado **CANDIDATA**. Pasarlo a VIGENTE lo decide una persona |
| H1 sí, H2 no | El motor **se abstiene** en la región que falle. Si falla un tercio, se saca del dominio |
| H1 no | No hay motor. Se publica el negativo |
| H3 en contra | Se descarta P3 y no hay motor con esta fórmula |

Las constantes que se publiquen son **estas mismas**: no se reajustan después con las 182. Si falla, no se prueba otra forma con estas estaciones.

## Límites conocidos

- **Solo 13 de las 182 están a más de 50 km y en otro río** que las de calibración; 106 están en otro río. Es una prueba para ríos dentro de la red medida, no para zonas lejanas. Se informa por separado, sin decidir.
- Ninguna cuenca de calibración se seca: el motor no sirve para arroyos intermitentes.
- El Q95 incluye embalses y captaciones de aguas arriba. No es el caudal ambiental ni el 7Q10, y no reemplaza el aforo ni lo que fije la autoridad ambiental.
- 151 de las 203 áreas no tienen otro mapa con qué contrastarse.
