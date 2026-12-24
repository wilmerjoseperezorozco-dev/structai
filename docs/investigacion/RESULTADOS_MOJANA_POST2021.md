# El Cauca bajó entre 1 y 2 metros aguas abajo de Caregato; no se puede decir aún si el lecho subió

Fecha: 2026-12-23. Protocolo: [preregistro, sección 3](PREREGISTRO_MOJANA_POST2021_2026-12.md), publicado en el commit `bc0965b2` antes de calcular. Issue #1488.

## Veredictos

| Hipótesis | Veredicto | Por qué |
|---|---|---|
| EN13: el boquete mantiene el río más bajo aguas abajo | **NO CONCLUYENTE** | Las Varas pasa todo; Achí falla el control previo por 4 cm |
| EN11: el lecho subió aguas abajo | **NO EVALUABLE** | El caudal publicado en Las Varas sale de la curva anterior a la rotura |
| EN12: llega menos sedimento | **NO EVALUABLE** | El transporte publicado se calcula con el caudal; no es una medición aparte |

## EN13: el efecto en los niveles

Nivel esperado con el dique cerrado menos nivel observado, en días con el río alto:

| Estación | Control 2020–jul 2021 | Sep 2021–dic 2022 | Jun 2024 en adelante |
|---|---|---|---|
| Las Varas | −0,01 m | **1,96 m** [1,31; 2,44] | 1,28 m [1,15; 1,40] |
| Achí | −0,14 m (límite: ±0,10) | **1,35 m** [1,16; 1,73] | 0,93 m [0,85; 1,08] |

- El efecto es unas diez veces mayor que el error del control. En Achí el error va en contra de la hipótesis, o sea que tiende a subestimar.
- Aun así, la regla exigía que las dos estaciones pasaran el control. No la cambiamos después de ver el resultado.

**Revisión posterior, exploratoria.** Medianas por trimestre y valores diarios:
- La diferencia pasa de unos 0 a unos 0,7 m en los diez días que siguen al 27 de agosto de 2021, en las dos estaciones a la vez.
- Se reduce durante las obras: 0,62 m en Las Varas y 0,45 m en Achí en el segundo trimestre de 2024. Sube otra vez, a cerca de 1,0 m, después de la nueva rotura del 6 de mayo de 2024.
- Con Margento, otra estación aguas arriba, el salto se repite. Un cambio de mira en una sola estación no explica este patrón.

## Qué significa

**Cerrar el boquete quita ese alivio.** Si el río volviera a comportarse como en 2015-2019, los niveles altos subirían del orden de 1 a 2 m en Las Varas y de 0,9 a 1,3 m en Achí frente a los de hoy. Eso no supera por sí solo lo que había antes de 2021: devuelve la situación anterior.

Lo que podría ser **peor** que antes es que el cauce haya perdido capacidad. Eso es EN11, y no se puede responder con las series publicadas.

El alivio de Achí y Las Varas tiene un costo: es el agua que entra a La Mojana. Este análisis no mide ese daño.

## Por qué EN11 y EN12 no se pueden evaluar

- En Las Varas, el 100 % de los días posteriores a la rotura usa la curva nivel–caudal anterior. En Las Flores sí cambió.
- Si el lecho subió, el caudal publicado en Las Varas está sobrestimado. Si bajó, subestimado. Por eso la caída publicada del caudal (−41 % en 2021-2022 y −28 % desde 2024, frente a Las Flores) es indicativa y no una medida.
- El transporte de sedimento se explica en más de 99,9 % por el caudal de cada año.

Se necesitan los aforos directos y la batimetría posterior a 2021.

## Indicio para EN14

| Rotura | Nivel en Las Flores (percentil de 2010-2026) |
|---|---|
| 27 de agosto de 2021 | 98,8 |
| 6 de mayo de 2024 | 80,2 |

La de 2024 ocurrió con un nivel que se supera uno de cada cinco días. Es compatible con una falla sin desborde, pero el dique estaba en obra. Dos casos no permiten concluir.

## Límites

- Los datos recientes del IDEAM son preliminares, y no conocemos los cambios del cero de las miras.
- El modelo se ajustó con 2015-2019. En 2021-2022 hubo La Niña y niveles más altos: parte del cálculo extrapola.
- Las Flores también bajó por estar cerca del boquete. Eso haría que el efecto real fuera mayor que el calculado.
- La ubicación de Caregato entre Las Flores y Las Varas se tomó de descripciones, no de coordenadas oficiales.
- No es una simulación de las obras anunciadas ni reemplaza el estudio hidráulico.

## Cómo repetirlo

`python scripts/hidro/mojana_post2021.py DIR` y `python scripts/hidro/mojana_post2021_exploratorio.py DIR`, con los CSV diarios del [almacén abierto del IDEAM](https://datos.ideam.gov.co/s3-estacionesideam). Semilla 20261223.
