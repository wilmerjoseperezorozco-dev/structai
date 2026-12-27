# Resultado de las curvas con datos horarios (EN25c)

Fecha: 2026-12-27. Reglas en el [preregistro](PREREGISTRO_CURVAS_HORARIAS_2026-12.md), publicado antes de analizar los datos. Código:
`scripts/hidro/curvas_horarias.py`; totales en `scripts/hidro/curvas_horarias_resultados.json`.

## Veredicto de H3: NO_EVALUABLE

El método horario no pasó su compuerta. En las 60 estaciones de comparación clasificó 59 (se pedían 30), pero coincidió con el método diario
en el **85 %** (se exigía 90 %) y dio por antigua al **21 %** de las que el diario daba como nuevas (tope 5 %).

| | Horario: antigua | Horario: nueva |
|---|---|---|
| Diario: antigua | 17 | 0 |
| Diario: nueva | **9** | 33 |

En las 162 sin evaluar clasificó 146 y dio por antiguas 31 (21 %). **Esa cifra no es un resultado**: queda a la espera de una compuerta válida.

## Lo que se encontró al revisar los desacuerdos (exploratorio)

La compuerta suponía que el método diario tenía la razón. En los 9 desacuerdos no la tenía: el año que dio por «distinto» cumple la curva
actual hora por hora. La causa exacta en cada estación no se aisló.

En las 60 estaciones, el año que el método diario marcó como distinto:

| Al mirarlo por horas | Estaciones |
|---|---|
| Era la misma curva: cambio falso | **18** |
| El cambio era real | 21 |
| Sin cambio marcado o sin horas suficientes | 21 |

**Consecuencia para el [censo](RESULTADOS_CENSO_CURVAS.md):** el método diario acorta la edad de las curvas. En esta muestra el error fue en
un solo sentido, así que las 55 estaciones de 10 años o más son un piso también por esta razón. H1 de EN25b no cambia. Las cifras de 2 y 5 años
quedan igual de cortas.

Una segunda cuenta, escrita aparte y sin interpolar, dio 18 cambios falsos y 20 reales; la diferencia es una estación.

## Qué falta

**Hecho en [EN25d](RESULTADOS_VALIDACION_HORARIA.md):** la validación en las 149 estaciones pasó. Lo que sigue se conserva como estaba.

El método horario no se ajustó con estos datos. Para validarlo hay que comparar cada vía con una respuesta directa, no con el método diario,
en estaciones no vistas: quedan 149 evaluadas con datos horarios, unos 537 MB.

## Qué no dice

- No se puede afirmar el 21 % de las 162 ni sumarlo al total del país.
- El hallazgo sobre el método diario se vio después de abrir los datos: hay que confirmarlo en estaciones nuevas.
- Una curva antigua puede seguir siendo válida: nunca «caudal falso». No se publican códigos de estación.
