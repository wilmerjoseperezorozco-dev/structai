# Resultados: lluvia media o aguacero máximo para estimar crecientes en Colombia (2026-12-29)

Preregistro: [`PREREGISTRO_LLUVIA_MAXIMA_COLOMBIA_2026-12.md`](PREREGISTRO_LLUVIA_MAXIMA_COLOMBIA_2026-12.md), subido en el commit `55cb07ad` antes de descargar la lluvia. Una sola corrida, sin cambiar programa ni criterios.

**En una frase:** el aguacero máximo sale un poco mejor que la media, pero la diferencia cabe en el azar. **No concluyente: M1 sigue igual.**

## Veredictos (T = 10 años, 266 estaciones, 46 bloques)

| Hipótesis | Diferencia de error cuadrático [IC 95 %] | Error que quita | Veredicto |
|---|---|---:|---|
| **H1.** Máxima frente a media | −0,040 [−0,105; +0,022] | 8,8 % | **NO CONCLUYENTE** |
| **H2.** Ambas frente a media | −0,041 [−0,093; +0,010] | 9,0 % | **NO CONCLUYENTE** |
| **H3.** Mejora útil y confirmada | – | – | **NO CONFIRMADA** |

La predicción era que H1 y H2 se cumplirían: **falló**. Una estación de las 267 no tenía 10 años completos de lluvia.

| Modelo | Error típico (veces) | Ancho del intervalo (veces) |
|---|---:|---:|
| Solo área | 1,59 | 10,1 |
| Área y media | 1,58 | 8,1 |
| Área y máxima | 1,52 | 7,6 |
| Área y ambas | 1,52 | 7,4 |

## Discusión

**1. El efecto observado (9 %) es del tamaño que la prueba solo detecta algo más de la mitad de las veces.** No se descarta la idea ni se puede afirmar.

**2. Con la lluvia media que ya usa M1, la ventaja casi desaparece.** Frente a ella, la máxima quita apenas 1,1 % [IC de la diferencia: −0,066; +0,055], y ambas 5,3 % [−0,060; +0,015]. Nuestra media (CHIRPS 3.0, 1991–2020) estima mejor que la de CAMELS-COL.
Cambiar M1 por la máxima no traería mejora apreciable.

**3. Llover en general sí importa.** La media quita 20 % del error del modelo de solo área [−0,195; −0,039], lo que coincide con lo ya sabido de M1.

## Mirada posterior (exploratoria, no cambia el veredicto)

- **Los Andes y el Pacífico apuntan en sentidos contrarios.** En los Andes la máxima quita 17 % [−0,157; −0,006] y en el Pacífico empeora 14 % [−0,058; +0,130]. Son 2 de 5 subgrupos mirados y el IC andino roza el 0: es una pista débil.
- **Otros periodos.** La ventaja va en el mismo sentido en los cinco y baja con el periodo de retorno: 13 % a 2 años y 4,5 % a 50. Usar ambas a 2 años da un IC apenas por debajo de 0 [−0,116; −0,002], uno de diez.
- **La lluvia es coherente.** La media de CAMELS-COL y la nuestra tienen correlación de 0,97; en 11 estaciones difieren más de 30 %.
- **Los aguaceros parecen suavizados.** El máximo diario típico de la cuenca es 55 mm. Es un promedio de cuenca y de satélite, no el de un pluviómetro.

## Qué se hace

- M1 no cambia y no se prueban otras lluvias con estas estaciones, como se fijó antes.
- La pista queda escrita y archivada. Para retomarla hacen falta **datos distintos**: lluvia máxima de pluviómetros del IDEAM o crecientes de otras estaciones, con preregistro nuevo.

**Calificación: 1 de 5** como hallazgo (el máximo fijado antes era 2). Su valor es evitar un cambio al motor que no está justificado.

## Límites

Crecientes ya usadas para ajustar M1; máximo horario, no pico instantáneo; lluvia de día completo; el Caribe (20 estaciones) no se puede evaluar aparte.

Lluvia: CAMELS-COL, Jimenez y otros, [doi:10.5281/zenodo.23598410](https://doi.org/10.5281/zenodo.23598410), CC BY 4.0. No se versiona.
