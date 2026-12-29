# ¿Tiembla más en 2026? Resultados SM1–SM6

Fecha: 2026-12-24. Issue #1525. [Preregistro](PREREGISTRO_RITMO_SISMICO_2026-12.md), guardado con commit antes de bajar el catálogo. Datos: [resultados_ritmo_sismico.json](resultados_ritmo_sismico.json).

**En el mundo no tiembla más que lo normal. En el norte de Suramérica y Panamá sí hubo un año muy fuerte. El Niño no muestra relación con los sismos, y nadie puede sacar de aquí una fecha.**

![Mapa de los sismos de 2026 sobre los límites de placa, y conteo anual de magnitud 7 o más](ritmo_sismico_2026.png)

## Conteo mundial hasta el 24 de diciembre

| Magnitud | 2026 | Media 1976–2025, a igual fecha | Rango normal (95 %) | Año máximo |
|---|---|---|---|---|
| ≥ 5,5 | 462 | 461 | 328–616 | 714 (2011) |
| ≥ 6,0 | 137 | 138 | 87–198 | 207 (2011) |
| ≥ 6,5 | 46 | 43 | 25–64 | 66 (1995) |
| ≥ 7,0 | 15 | 14 | 7–22 | 24 (2010) |
| ≥ 7,5 | 5 | 4 | 1–9 | 10 (2007) |

La energía liberada en 2026 ocupa el puesto 25 de 51 años. En los últimos 30 días hubo 29 sismos M ≥ 5,5; lo usual son 37.

## Veredictos

| Id | Resultado | Veredicto |
|---|---|---|
| **SM1** Más sismos fuertes que lo normal | 15 con M ≥ 7 y 46 con M ≥ 6,5: dentro del rango | **No confirmada** |
| **SM2** Hay ciclos o rachas | 636 sismos sin réplicas; los tiempos de espera son como los del azar (p = 0,30) | **No confirmada** |
| **SM3** Están en los bordes de placa | 83 % a menos de 200 km, en una franja que ocupa el 17 % de la Tierra (4,8 veces) | **No confirmada** por el criterio de 85 %; la concentración es clara |
| **SM4** El Niño cambia el ritmo | +3,1 % (p = 0,28); la prueba solo habría visto cambios de 7,7 % o más | **No evaluable** a 5 % |
| **SM5** El mapa del pasado anticipa dónde | El 10 % más activo contiene el 98 % de los 137 sismos M ≥ 6; la franja de placas de igual área, el 61 % | **Confirmada** |
| **SM6** Un sismo grande dispara otros lejos | Ritmo 0,97 veces el previo [0,85; 1,11] tras 217 sismos M ≥ 7,5 | **No confirmada** |

- **SM3:** el umbral de 85 % lo puse yo y no se mueve. A 300 km la cifra es 93 %. En 1976–2025, a 200 km, fue 86 %. Los que faltan son sismos profundos o dentro de continentes.
- **SM4:** con El Niño fuerte (ONI ≥ 1,5, 34 meses) el cambio es −0,7 %. Si El Niño moviera los sismos, ahí se vería más.
- **SM5:** se repitió para cada año de 2006 a 2025 entrenando solo con el pasado: 95 % en promedio, 92 % el peor año, y ganó a las placas los 20 años.
- **SM6:** no descarta un aumento de hasta 11 %. No dice nada sobre las réplicas cercanas, que sí existen.

## La región sí tuvo un año excepcional (exploratorio)

Entre 5° S y 14° N, y 83° y 66° O, hubo **cuatro sismos de magnitud 7 o más en 2026**. Entre 1976 y 2025 nunca hubo más de uno por año.

| Fecha (UTC) | Magnitud | Profundidad | Lugar (USGS) |
|---|---|---|---|
| 24 de junio | 7,2 y 7,5 | 10 km | Costa de Venezuela: San Felipe y Catia La Mar |
| 10 de agosto | 7,4 | 116 km | San José del Palmar, Colombia |
| 9 de octubre | 7,7 | 10 km | Panamá |

**Cómo leerlo:** la caja se escogió después de ver los datos. En 19 de los últimos 51 años hubo en **alguna** parte del mundo cuatro o más sismos M ≥ 7 en un radio de 1.100 km. Es raro aquí, no en el planeta. Los dos de Venezuela son una misma secuencia. No indica que venga otro ni que ya pasó el riesgo.

## Las noticias que motivaron la pregunta

- **México, 6,8:** 30 de noviembre, Chiapas, a 127 km de profundidad.
- **Turquía:** 5,8 el 19 de diciembre y 5,3 el 21, cerca de Erciş, provincia de Van.
- **Ecuador:** los aluviones y las inundaciones los causa la lluvia de El Niño, no los sismos. El ONI de septiembre–noviembre es 2,73. Son dos amenazas distintas que coincidieron.

## Qué queda en el código

- `contrato_motor.ritmo_sismico`: `rango_normal_anual` y `fraccion_capturada`, con pruebas. El script las usa y da el mismo resultado.
- Reglas **AB-DVT-SM2-1525** y **AB-DVT-SM4-1525**: no se pronostican sismos, ni con ciclos ni con El Niño.
- Ningún motor cambia. Para diseñar manda la amenaza de la NSR-10, que ya se apoya en la idea de SM5.

## Límites

- Magnitudes de distinto tipo mezcladas, como las publica el USGS. Los eventos recientes pueden revisarse.
- Quitar réplicas con ventanas fijas (Gardner y Knopoff) es una convención.
- 98 % suena a predicción, pero el 10 % de la Tierra son 51 millones de km². Dice **dónde es habitual**, no cuándo.
- M ≥ 5,5 no mide daño.

## Enmienda del 2026-12-28

La auditoría de Codex señaló dos defectos de las funciones, y los dos eran ciertos: al rango de un año incompleto le faltaba el azar de contar solo una parte (`e·(1 − e)·m`), y con celdas empatadas la fracción capturada dependía del orden. Se corrigieron y se repitió el cálculo con los mismos datos: **todas las cifras salen iguales**. En 2026 faltaba solo el 2 % del año, y ningún corte cayó entre celdas empatadas. Ningún veredicto cambia.
