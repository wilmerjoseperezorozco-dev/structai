# Resultado: cuánto cambia el caudal al renovar la curva (EN25e)

Fecha: 2026-12-27. Issue #1582. Reglas en el [preregistro](PREREGISTRO_SALTO_CURVAS_2026-12.md), publicado antes de medir. Código:
`scripts/hidro/salto_curvas.py`; totales en `scripts/hidro/salto_curvas_resultados.json`.

## Veredictos

- **H6, CONFIRMADA.** Cuando una estación renueva su curva, el caudal para el mismo nivel cambia **18 % en aguas altas** en la estación mediana (IC97,5
  15–22 %; 191 estaciones). El umbral era 10 %.
- **H7, CONFIRMADA, pero débil.** El cambio es mayor cuando la curva anterior duró más (ρ = 0,19; p = 0,0005; 314 renovaciones en 84 estaciones). **La predicción
  del preregistro era que no pasaría: estaba equivocada.**

| Cambio al renovar, para el mismo nivel | Mediana | Una de cada cuatro supera | Una de cada diez supera |
|---|---|---|---|
| Aguas altas (191 estaciones) | 18 % | 35 % | 83 % |
| Aguas bajas (182 estaciones) | 36 % | 82 % | 182 % |

El caudal sube en 219 renovaciones y baja en 245: no hay un sentido claro.

| Años que duró la curva anterior | Renovaciones | Cambio mediano en aguas altas |
|---|---|---|
| 1 | 109 | 10 % |
| 2 a 4 | 136 | 19 % |
| 5 o más | 69 | 27 % |

## Por qué H7 es débil

Un ρ de 0,19 explica muy poco de una renovación concreta. El efecto se mantiene dentro de cada estación (p = 0,007), pero si se quitan las curvas que duraron
un solo año baja a ρ = 0,10 (p = 0,08). Buena parte viene de que las curvas de un año cambian poco. **No sirve para decir cuánto error suma cada año.** Estas dos
pruebas se hicieron después de ver el resultado.

## Comprobaciones

- Un segundo programa, con otra librería y otra fórmula para el tamaño, dio la misma mediana (17,75 %) en las mismas 191 estaciones.
- Con los 16 corrimientos del cero incluidos, 18 %. Con umbral de renovación de 5 %, 20 %.
- Solo ríos con caudal mediano de 5 m³/s o más, 17 %. Solo la última renovación de cada estación, 18 %. (Posteriores.)

## Qué significa para las curvas antiguas de #1512

Si una de las 108 curvas de 10 años o más se renovara, un cambio de ese orden sería normal según lo que ha pasado en la red. **No se puede decir que su caudal esté
errado en 18 %:** las curvas se renuevan cuando los aforos se apartan, así que las que siguen iguales pueden ser justamente las estables.

## Límites

- 180 de las 371 estaciones no aportan a H6: no tuvieron una renovación medible en los años con datos horarios.
- Solo se mide en niveles vistos en los dos años. Las crecientes mayores quedan por fuera.
- No dice cuál de las dos curvas es mejor, ni separa un cambio del cauce de una corrección de la curva.
- Sin revisión de pares. No se publican códigos de estación.
