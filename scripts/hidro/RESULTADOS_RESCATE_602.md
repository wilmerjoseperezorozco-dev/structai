# #602 — Rescate de DVT-REG-B0: caudal regional por régimen de pendiente

**Veredicto confirmatorio: NO PASA.** B0 se queda como motor; no se gradúa nada nuevo. La regla DVT-NOEST no se reescribe.

- Preregistro congelado antes de calcular el p90 y antes de ver caudales del held-out:
  [comentario 7526732010 de #602](https://github.com/wilmerjoseperezorozco-dev/structai/issues/602#issuecomment-7526732010) (2026-12-08).
- Épica: #601. Familia de Holm: 28 pruebas.
- Código:
  - `rescate_602_cuencas.py` (delineación + p90; no lee caudales);
  - `rescate_602_analisis.py` (análisis).
- Salidas:
  - `rescate_602_cuencas.csv`;
  - `rescate_602_resultados.json`.

## Datos

| Conjunto | Definición | Delineadas | Excluidas |
|---|---|---|---|
| Calibración | Las 257 de #151 (n ≥ 30, rep ≤ 0,10, r1500) | 257 (se reproducen idénticas; verificado en el depto 08: área 42,75658 km², pendiente media 2,257 %) | — |
| Held-out | n ≥ 30 y rep > 0,10: 160 estaciones | 144 | 7 por tocar el borde del DEM; 9 fuera de los 25 departamentos procesados (sin polígono) |

La tubería es la misma de `cuencas_estaciones.py`: DEM Copernicus GLO-30 remuestreado a 90 m, snap r1500, área ≥ 5 km², margen ≥ 3 celdas. La lluvia es la climatología CHIRPS 1991–2020. **Límite declarado:** el held-out es de calidad menor (su ajuste GEV es menos representativo, rep > 0,10).

### Estratos por p90 de pendiente

| Estrato | Calibración | Held-out |
|---|---|---|
| Montaña (p90 > 15 %) | 232 | 138 |
| Intermedio (5–15 %) | 13 | 3 |
| Llanura (< 5 %) | 12 | 3 |

**El p90 casi no estratifica:** el 90 % de la calibración y el 96 % del held-out caen en «montaña». Con la pendiente media el reparto era 215/18/24. Intermedio y llanura quedan «no medibles» (n < 30 en el held-out), como fijaba el preregistro.

## Prueba confirmatoria (T = 10, held-out, montaña, n = 138, 35 bloques de 1° × 1°)

Factor de error típico, exp(mediana |ε|):

| Modelo | Factor |
|---|---|
| ME-montaña (ln Q = ln a + b ln A + c ln P) | **1,55** |
| B0-E montaña | 2,04 |
| B0 nacional | 1,97 |

Diferencia d = mediana|ε|(base) − mediana|ε|(ME), con bootstrap pareado por bloques (10 000 réplicas, semilla 602):

| Frente a | d | IC95 | p unilateral | Umbral Holm (1.º de 28) |
|---|---|---|---|---|
| B0-E montaña | 0,273 | [0,056; 0,572] | 0,0072 | 0,0018 |
| B0 nacional | 0,235 | [0,042; 0,529] | 0,0021 | 0,0018 |

Los dos IC95 excluyen 0, pero **ninguno de los dos p sobrevive a Holm**. Como el criterio exige las tres condiciones, el resultado es **NO PASA**.

**Alcance del veredicto con Holm completo.** Holm ordena los 28 p de la familia de menor a mayor y compara el k-ésimo con 0,05/(29 − k). El p decisivo de esta prueba es el mayor de los dos, 0,0072. Solo pasaría si al menos 22 de las otras 27 pruebas de #601 rechazan con un p menor, porque entonces su umbral sería 0,05/6 = 0,0083. Con 21 o menos, el umbral es 0,05/7 = 0,0071 o menor. En la práctica no ocurrirá.

**Consecuencia para los demás rescates:** ninguna prueba de la familia con p ≥ 0,0072 puede rechazarse mientras esta no se rechace.

## Secundarias (exploratorias; no cambian el veredicto)

**Montaña, todos los periodos de retorno, held-out.** ME tiene menos error que B0-E en todos los T:

| T (años) | ME | B0-E | B0 |
|---|---|---|---|
| 2 | 1,55 | 1,91 | 1,84 |
| 5 | 1,53 | 2,06 | 1,98 |
| 10 | 1,55 | 2,04 | 1,97 |
| 25 | 1,65 | 2,25 | 2,11 |
| 50 | 1,79 | 2,37 | 2,34 |

**Validación ciega dentro de las 257** (exclusión de 50 km y misma corriente, protocolo de #151), en montaña: ME y B0-E casi empatan en todos los T.

| T (años) | ME | B0-E |
|---|---|---|
| 2 | 1,65 | 1,66 |
| 10 | 1,66 | 1,73 |
| 50 | 1,66 | 1,79 |

**Lectura (hipótesis, no evidencia):** la ventaja de ME aparece en el held-out y no en la calibración. Una explicación posible es que las estaciones con rep > 0,10 tienen un Q/A más disperso, y eso castiga más a una constante que a un modelo con área y lluvia. Si es así, la ventaja vendría de la calidad del conjunto y no de la física de la estratificación. No se puede separar con estos datos.

**Con la pendiente media en lugar del p90:** montaña sale 126 en el held-out, con el mismo patrón (ME 1,56 frente a B0-E 2,02 en T = 10). Intermedio y llanura del held-out tienen 12 y 6 estaciones: solo se describen y sus factores (2,5–11) son inestables.

**Intermedio y llanura por p90:** tienen 3 estaciones en el held-out y 12–13 en la calibración, así que no son medibles. En llanura, la validación interna da un factor de 11 para ME frente a 4,6 para B0-E: ME extrapola mal con 12 cuencas.

## Consecuencias

1. **B0 se mantiene** como motor `caudal_regional` (VIGENTE, sin cambios). DVT-NOEST tampoco cambia.
2. Se registra **DVT-REG-PEND** como NO_CONFIRMADA, con destino LIMITE.
3. **Corrección a la hipótesis de partida:** el problema de M2 no era mezclar montaña y llanura. La muestra de IDEAM con n ≥ 30 es casi toda de montaña con cualquier corte, de modo que estratificar por pendiente no puede rescatar la llanura: no hay estaciones.
4. **Si se quiere volver a intentar** (sería un preregistro nuevo, no este): un held-out de calidad comparable a la calibración, por ejemplo estaciones nuevas de IDEAM con rep ≤ 0,10 cuando acumulen años, o aforos de otra fuente. Así se distingue «mejor modelo» de «conjunto más disperso».

## Insumos descargados (autorizados por Wilmer el 2026-12-08; solo caché local, no versionados)

| Insumo | Fuente | Caché | Tamaño |
|---|---|---|---|
| DEM GLO-30 por departamento | AWS `copernicus-dem-30m` (cop-dem-glo-30, lectura en flujo) | `scripts/satelite/_cache/dem90_DD.tif` | 741 MB (25 deptos) |
| Polígonos municipales | ANH (servicio público) | `scripts/satelite/_cache/poligonos_DD.geojson` | 8,9 MB (25 deptos) |
| CHIRPS v3.0 mensual 1991–2020 → climatología anual | UCSB CHC | `scripts/hidro/_cache/lluvia_media_anual_1991_2020.npz` | 21 MB; sha256 `ee9694c4e092a4420eedd084661412e11f93636f85e90ba0e8f7ccd786448c6a` |

Las coordenadas de las estaciones salen de la tabla pública `ideam_estaciones_caudal` de Supabase, en solo lectura.
