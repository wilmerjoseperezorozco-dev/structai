# Preregistro: ¿el modelo de área y lluvia estima mejor las crecientes? (#1568)

Escrito el 2026-12-27, antes de bajar las crecientes de las estaciones nuevas. Código: `scripts/hidro/modelo_lluvia.py`. Las atribuciones de
HydroSHEDS y CAMELS-COL están en [`PREREGISTRO_CUENCAS_NACIONALES_2026-12.md`](PREREGISTRO_CUENCAS_NACIONALES_2026-12.md).

## Modelos, ya congelados

Ajustados solo con las 254 estaciones de calibración. Los números están en `modelo_lluvia_congelado.json` y no se vuelven a tocar.

- **B0** (el del motor): Q = q · A. Para T = 10, q = 0,425.
- **M1:** Q = a · A^b · P^c. Para T = 10: ln Q = −6,556 + 0,621 ln A + 1,077 ln P, con intervalo de 0,29 a 2,99 veces el valor central.
  El intervalo sale de los errores de la validación ciega, no de los del propio ajuste.

## Estaciones de prueba

- **Nuevas:** estaciones del IDEAM que #151 dejó por fuera por tener menos de 30 años o terminar antes de 2000. Nunca se han usado. Se exige 15 años
  o más y como máximo 10 % de valores repetidos.
- **Aparte:** las 144 de #1568. Su error con B0 ya se conoce, así que no son datos vírgenes. Con M1 y estas cuencas no se han calculado.
- En las dos se aplican las exclusiones de #1568 (brazos y canales, área de 5 a 20.000 km², balance con la lluvia) y el dominio de la calibración: área de
  14,7 a 16.997 km² y lluvia de 768 a 7.811 mm.

## Hipótesis (T = 10 años)

- **H1.** M1 se equivoca menos que B0. La media de |error M1| − |error B0| en **nuevas y aparte juntas** tiene un IC 95 % por bloques de 1° por debajo de 0,
  y la media en las **nuevas solas** también es negativa. *Predicción: se cumple.*
- **H2.** El intervalo de M1 cubre entre 85 y 97 % de las **nuevas**, y al menos 80 % en cada región con 30 o más. *Predicción: no se cumple.* Los
  registros cortos dan crecientes más ruidosas, y B0 ya bajó a 84 % en las estaciones aparte.

Si quedan menos de 60 estaciones nuevas o menos de 20 bloques: **NO EVALUABLE**.

## Qué decide

| H1 | H2 | Consecuencia |
|---|---|---|
| sí | sí | M1 pasa a candidata para la evidencia 1.1.0 del motor, que revisa una persona (#1562) |
| sí | no | M1 es la nueva línea base, pero su intervalo no se publica |
| no | – | El motor sigue con B0 y su advertencia |

## Por qué la media y no la mediana

En #1568 se comparó con la mediana. Aquí se usa la media porque detecta mejor la mejora. Simulado con las 254 de calibración, la probabilidad de detectarla
con 150 estaciones es de 87 % con la media y de 45 % con la mediana; con 220, de 94 % y 67 %. Se eligió antes de ver las estaciones de prueba.

## Control

El código vuelve a ajustar 10 estaciones conocidas de calibración, bajadas de la misma fuente. Si alguna difiere más de 1 % de la creciente publicada para
T = 10, se detiene sin leer nada más.

## Se informa sin decidir

Los otros cuatro periodos de retorno, las aparte solas, las nuevas con 20 años o más y la cobertura de B0. Con registros de 15 años, T = 25 y 50 son extrapolación.

## Límites

- Una creciente estimada con pocos años es incierta, y ese ruido cuenta como error de los dos modelos.
- El balance con la lluvia usa el caudal medio: descarta áreas malas, pero no corrige ninguna.
- Algunas estaciones nuevas están cerca de las de calibración. Eso puede favorecer a los dos modelos.
- El dato es el máximo horario, no el pico instantáneo. No sustituye el estudio hidrológico de un proyecto.
