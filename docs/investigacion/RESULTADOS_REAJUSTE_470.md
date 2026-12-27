# Con las áreas revisadas, el modelo de área y lluvia pasa la validación por zonas (#1568)

Preregistro: [`PREREGISTRO_REAJUSTE_470_2026-12.md`](PREREGISTRO_REAJUSTE_470_2026-12.md) (commit f89586e9, subido antes de correr con datos reales). Las atribuciones de
HydroSHEDS y CAMELS-COL están en [`PREREGISTRO_CUENCAS_NACIONALES_2026-12.md`](PREREGISTRO_CUENCAS_NACIONALES_2026-12.md).

## Resumen

- **H1 y H2 se cumplen.** Es la fila «sí / sí»: M1 se propone para la evidencia 1.1.0 del motor (#1562). Decide una persona. **El motor no cambia.**
- **Son datos reutilizados.** El resultado es coherente con lo que ya se tenía; no es una confirmación independiente.
- **El intervalo no vale en ríos a los que les falta agua.** Allí acierta 6 de 20 veces.

## Resultado preregistrado (T = 10 años, 470 estaciones, 57 bloques)

| | Criterio | Resultado | Veredicto |
|---|---|---|---|
| **H1** | IC 95 % de la diferencia de error por debajo de 0 | −0,177 [−0,241; −0,120] | **CONFIRMADA** |
| **H2** | 85 a 97 % en total y ≥ 80 % en cada grupo con n ≥ 30 | 90,2 % en total; el grupo más bajo, 84,4 % | **CONFIRMADA** |

La predicción de H1 acertó. **La de H2 falló:** se esperaba que no pasara.

| Grupo | n | Cobertura M1 | IC 95 % | Cobertura B0 |
|---|---:|---:|---|---:|
| Andina | 265 | 90,9 % | 85–96 | 90,2 % |
| Pacífica | 91 | 92,3 % | 85–100 | 91,2 % |
| Caribe | 62 | 87,1 % | 79–94 | **79,0 %** |
| Orinoquia | 32 | 84,4 % | 56–100 | 87,5 % |
| Amazonia (no decide) | 20 | 90,0 % | 69–100 | 100 % |
| Área baja / media / alta | 157 / 156 / 157 | 84,7 / 92,3 / 93,6 % | desde 79 | 85,4 / 93,6 / 88,5 % |
| Lluvia baja / media / alta | 157 / 156 / 157 | 87,9 / 89,1 / 93,6 % | desde 82 | 85,4 / 91,0 / 91,1 % |

En la Orinoquia y en las cuencas pequeñas el margen es corto: el dato pasa, pero su IC baja de 80 %.

## Números del modelo

ln Q = a + b ln A + c ln P, con A en km², P en mm/año y Q en m³/s. El intervalo es un factor sobre el valor central.

| T (años) | a | b | c | Intervalo | Error típico B0 → M1 | Cobertura | Grupo más bajo |
|---:|---:|---:|---:|---|---|---:|---|
| 2 | −9,030 | 0,773 | 1,197 | 0,34 a 2,66 | 1,66 → 1,51 | 90,0 % | 84,1 % |
| 5 | −7,259 | 0,696 | 1,081 | 0,32 a 2,66 | 1,74 → 1,57 | 90,0 % | 81,2 % |
| **10** | **−6,245** | **0,648** | **1,016** | **0,32 a 2,88** | **1,81 → 1,55** | **90,2 %** | **84,4 %** |
| 25 | −5,064 | 0,588 | 0,943 | 0,28 a 3,47 | 1,93 → 1,61 | 89,8 % | 81,5 % |
| 50 | −4,236 | 0,544 | 0,893 | 0,25 a 3,84 | 1,99 → 1,65 | 90,2 % | 80,9 % |

Dominio: 7 a 16.997 km² y 768 a 8.813 mm. El intervalo sigue siendo ancho: entre sus límites hay 8,9 veces. Sirve para una primera estimación, no para diseñar.

## ¿Fue la limpieza o el modelo?

**La limpieza no es la que hace pasar la prueba.** Con las 494, incluidas las 24 malas, el criterio también se cumpliría (90,3 %; grupo más bajo, 84,4 %). Lo que cambia es el ancho:
de 11,9 veces a 8,9. Sin las 151 que no tienen contraste, el resultado es parecido (90,6 %; grupo más bajo, 85,0 %).

En la prueba anterior M1 cubrió 36 de 46 andinas nuevas y falló. Aquí, con las mismas 46, cubre 37; sin las de área mala, 34 de 40 (85 %). La mejora en ese grupo es pequeña. El
criterio pasa en buena parte porque ahora se mide con 265 andinas y no con 46.

**Predecir una región sin haber visto ninguna de sus estaciones:** Andina 93,2 %, Pacífica 92,3 %, Orinoquia 84,4 %, Caribe 82,3 %.

## Dónde falla: ríos a los que les falta agua

Exploratorio y posterior al resultado; **no cambia el veredicto** (`reajuste_470_subgrupos.py`).

| Estaciones | n | Dentro del intervalo |
|---|---:|---:|
| Sale por el río menos del 20 % de la lluvia | 20 | **6 (30 %)** |
| Las demás | 450 | 418 (92,9 %) |

Son ríos secos, regulados o captados, o con el área mal medida y sin detectar. El modelo no puede saberlo solo con área y lluvia. Si M1 llega al motor debe advertirlo, y la función
`falta_agua` ya permite detectarlo cuando se conoce el caudal medio.

## Qué sigue

- Preparar la evidencia 1.1.0 con M1, su dominio y las dos advertencias (datos reutilizados y ríos con poca agua) para revisión humana en #1562.
- Mirada humana a las 24 estaciones excluidas.
- Una prueba independiente necesita años nuevos, otra fuente u otro país.

## Límites

Máximo horario, no pico instantáneo. Lluvia media anual, no la de la tormenta. En la lluvia media el modelo se queda corto: la mediana observada es 1,26 veces la estimada. No
sustituye el estudio hidrológico de un proyecto.

Datos: `scripts/hidro/reajuste_470_resultados.json` y `reajuste_470_subgrupos_resultados.json`.
