# Cuencas con drenaje nacional: áreas corregidas, pero el intervalo no pasa la prueba aparte (#1568)

Preregistro: [`PREREGISTRO_CUENCAS_NACIONALES_2026-12.md`](PREREGISTRO_CUENCAS_NACIONALES_2026-12.md) (commit cc7a4271, subido antes de cruzar áreas y
crecientes). Las atribuciones de HydroSHEDS y CAMELS-COL están allí.

## Resumen

- **Las áreas quedaron mucho mejor.** Magdalena: de 14 a 250.227 km². Cauca: de 440 a 41.454 km². Chicamocha: de 6 a 9.435 km².
- **H1, la que decide, no se cumple.** El intervalo cubre 84,0 % de las 144 estaciones aparte y se exigía 85 %. **No se proponen constantes nuevas.**
- **El modelo de área sola ya no es la mejor opción simple.** Sumar la lluvia de la cuenca reduce el error (H5), al revés de lo que concluyó #151.

## Resultado preregistrado (T = 10 años, 254 de calibración y 144 aparte)

| | Criterio | Resultado | Veredicto |
|---|---|---|---|
| **H1** | aparte entre 85 y 97 %, y ≥ 80 % por región con n ≥ 30 | 84,0 % (Andina 85,6 %, n = 90) | **NO CONFIRMADA** |
| H2 | límite superior < 8 veces el central | 3,9 veces (antes 25,3) | CONFIRMADA |
| H3 | error típico < 1,70 en validación ciega | 1,65 (antes 1,81) | CONFIRMADA |
| H4 | Caribe ≥ 85 % en validación ciega | 82,1 %, pero n = 28 | NO EVALUABLE |
| H5 | M1 (área y lluvia) mejora a B0 | −0,076 [−0,194; −0,012] | CONFIRMADA |

H1 falla por poco: 121 de 144, y hacían falta 123. No se mueve el criterio. Además, el error típico en las estaciones aparte es 2,06, peor que
el 1,65 de la validación ciega. Esas estaciones tienen un ajuste menos representativo, y con estos datos no se puede separar ese efecto del modelo.

| T (años) | q (m³/s por km²) | Límites ÷ central | Cobertura ciega | Cobertura aparte |
|---:|---:|---:|---:|---:|
| 2 | 0,251 | 0,18 a 3,3 | 88,6 % | 86,8 % |
| 5 | 0,348 | 0,17 a 3,6 | 88,6 % | 83,3 % |
| 10 | 0,425 | 0,18 a 3,9 | 89,0 % | 84,0 % |
| 25 | 0,520 | 0,19 a 4,4 | 88,6 % | 82,6 % |
| 50 | 0,589 | 0,19 a 5,4 | 88,6 % | 84,0 % |

## Corrección a #1566

Allí dije que el valor central del motor podía estar alto cerca de un 15 %. **No se sostiene.** Con áreas corregidas queda en 0,425, casi igual al
0,427 del motor. La bajada venía de quitar cuencas en vez de corregirlas. Lo que sí se confirma es que el límite superior estaba inflado.

## El Caribe

El problema baja pero no desaparece. Con áreas corregidas, el error típico allí es 2,7, frente a 1,5 en la Andina. Quedan 28 estaciones: se fueron 19 en brazos y
canales, 11 del bajo Magdalena y otros ríos de más de 20.000 km², y 7 que no cuadran con la lluvia. No alcanza para concluir.

## Sensibilidad

H1 falla también con todas las áreas automáticas (82,5 %), con margen de lluvia 1,2 (82,9 %) y sin tope de área (77,2 %). H5 se mantiene en las cuatro
variantes. Sin tope de área, el error de B0 sube a 2,03 y el de M1 queda en 1,51: el caudal por km² baja en los ríos grandes, y una constante no lo puede seguir.

**Cambio al ejecutar.** La variante sin tope falló porque hay cuencas que se salen del mapa de lluvia. Se le añadió un filtro antes de ver ningún
resultado. El análisis principal no cambió.

## Qué sigue

- El motor conserva sus constantes y su advertencia. #1562 no tiene por ahora constantes nuevas que revisar.
- Evaluar M1 con un preregistro propio. Las estaciones aparte ya se usaron aquí para B0: hay que declararlo o buscar datos nuevos.
- Repetir con estas cuencas la no estacionariedad, #602, el régimen térmico y la pendiente del cauce.

Datos: `scripts/hidro/cuencas_nacionales.csv`, `revalidar_cuencas_resultados.json`.
