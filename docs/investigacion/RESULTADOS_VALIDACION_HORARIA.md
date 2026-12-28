# Resultado de la validación horaria (EN25d)

Fecha: 2026-12-27. Reglas en el [preregistro](PREREGISTRO_VALIDACION_HORARIA_2026-12.md), publicado antes de leer las 149 estaciones. Código:
`scripts/hidro/validar_horario.py`; totales en `scripts/hidro/validar_horario_resultados.json`.

## Veredictos

- **H4, CONFIRMADA.** De 97 años que el método diario dio por «distintos», **41 (42 %; IC97,5 32–54 %)** cumplen la curva actual hora por hora. El
  umbral era 20 %.
- **H5, CONFIRMADA.** Con las horas de años anteriores escondidas, el método horario acertó en **111 de 116 (96 %)** y dio por antiguas a 2 de 72 nuevas (2,8 %).

| | A ciegas: antigua | A ciegas: nueva |
|---|---|---|
| Con todas las horas: antigua | 41 | 3 |
| Con todas las horas: nueva | 2 | 70 |

## Estimación descriptiva del país

La compuerta que habilita estas cifras se fijó **después** de haber visto el conteo de las 162, así que son una estimación y no una prueba. H3 de EN25c
sigue NO_EVALUABLE.

| Estaciones activas | Evaluadas | Curva de 10 años o más | Peor caso (todas las activas) |
|---|---|---|---|
| Las 209 del censo diario | 201 | 77 (38 %) | 37 % |
| Las 162 que faltaban | 146 | 31 (21 %) | 19 % |
| **País: 371** | **347** | **108 (31 %; IC95 26–36 %)** | **29 %** |

El censo diario contaba 55. Quedan 24 sin evaluar: 21 cuyos datos no llegan a 10 años o no lo permiten y 3 sin curva reproducible.

## Comprobaciones

- Un segundo programa, escrito aparte con otra librería, dio 108 de 347, igual en todas las clases.
- **Tolerancia:** con 1 % salen 106 y con 3 %, 110. Sin el margen absoluto de 0,02 m³/s, 106: no es un efecto de los ríos pequeños.

## Límites

- En las 162, la prueba a ciegas acierta 90 % (sin veredicto, ya se habían abierto) y se equivoca sobre todo dando por **nuevas** 9 curvas antiguas. Ahí la cifra puede
  quedarse corta.
- **No son caudales falsos.** Una curva antigua puede seguir vigente si el cauce no cambió. Falta saber si hubo aforos que la confirmaron.
- Mide si el caudal publicado sale de la misma curva, no si la curva es buena.
- «Activa» es que publicó caudal desde 2023 en el almacén consultado. No hay revisión de pares ni de un hidrólogo. No se publican códigos.
