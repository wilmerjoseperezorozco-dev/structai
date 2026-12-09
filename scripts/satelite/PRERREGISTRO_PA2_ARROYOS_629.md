# Prerregistro P-A2 (#629 A2, teoría candidata A): ¿la pendiente de las microcuencas explica las crecientes súbitas mejor que la pendiente municipal?

Fijado el 2026-12-09, **antes** de calcular la variable de microcuencas y antes de cruzar cualquier pendiente con los eventos. Decisiones de criterio tomadas por Wilmer el 2026-12-09: la variable de microcuenca y la guarda de correlación.

## Declaración de lo ya visto

Lo que se conoce antes de este análisis:
- **Exploratorio de #603.** Detectabilidad por lluvia de las crecientes súbitas (AUC de P(t) 0,81 y de P48 0,84) y el p90 de P48 en días sin evento (25,8 mm).
- **Conteos para estimar el poder.** 80 eventos de creciente súbita en 50 municipios; 54 en 2019–2022 y 26 en 2023–2024.
- **Datos que existen pero no se han cruzado.** La pendiente media municipal (`dem_poligonos_caribe.json`) y el inventario piloto del Atlántico (31 microcuencas).

No se ha cruzado ninguna pendiente con los eventos.

## Predicción de la teoría A

La variable de microcuencas (representativa del proceso, condición 2) **mejora** el modelo de crecientes súbitas. La pendiente media municipal (no representativa) **no** lo mejora.

## Unidad, periodo y desenlace

- **Unidad:** los 195 municipios de `dem_poligonos_caribe.json`.
- **Desenlace:** número de días distintos (municipio, fecha) con evento UNGRD de clase `rapida` (CRECIENTE SÚBITA o AVENIDA TORRENCIAL), tomados de `rescate_603_eventos_inundacion.csv`.
- **Calibración:** del 2019-01-01 al 2022-12-31.
- **Held-out:** del 2023-01-01 al 2024-12-31.

## Variables

| Variable | Definición fijada |
|---|---|
| `E` (exposición a lluvia) | Días con P48 ≥ **50 mm**, donde P48(t) = P(t−1) + P(t) es la media municipal de CHIRPS v3 diario (`chirps_diario_colombia.json`). Se cuenta por separado en cada periodo. El umbral de 50 mm se fija sin ajuste. |
| `log_pob` | ln de la población (`panel_caribe.csv`) |
| `pend_mun` | Pendiente media municipal, en % (`dem_poligonos_caribe.json`) |
| `F_torr` | Fracción del área municipal cubierta por **microcuencas torrenciales**: área de 2 a 100 km², pendiente media ≥ 5 % y Tc de Kirpich ≤ 120 min |

**Cómo se delimitan las microcuencas para `F_torr`:**
1. Se usa Copernicus DSM GLO-30, leído por red sin guardar rásteres, sobre el rectángulo del municipio ampliado 15 km.
2. Se rellenan las depresiones y se calculan las direcciones D8 (pysheds).
3. Una **salida** es toda celda de cauce (acumulación ≥ 2 km²) cuya celda siguiente aguas abajo tiene acumulación > 100 km², o es mar, o es nodata, o queda fuera del recorte.
4. La microcuenca es el área de captación de esa salida. Por construcción tiene entre 2 y 100 km², y las microcuencas no se solapan.
5. **Tc** = 0,0195·L^0,77·S^−0,385 (en min), con L la ruta de flujo más larga y S = (cota del punto más lejano − cota de la salida) / L.
6. `F_torr` = celdas del polígono municipal que caen en microcuencas que cumplen los tres criterios, dividido entre todas las celdas del polígono.

## Modelos

Binomial negativa NB2 por máxima verosimilitud (`scipy`), con offset ln(años del periodo):

- M0: ln μ = a + b·ln(1 + E) + c·log_pob
- M_mun: M0 + d·pend_mun_z
- M_micro: M0 + d·F_torr_z

La z se calcula con la media y la desviación estándar de los 195 municipios. Los parámetros, incluida la dispersión α, se ajustan **solo con la calibración**. En el held-out se usan el `E` del held-out y el offset ln 2.

## Métrica y prueba

- **Métrica:** ΔLL_x = Σ_municipios [ln P_NB(y_h | M_x) − ln P_NB(y_h | M0)] sobre el held-out.
- **IC95:** bootstrap de municipios, 10 000 réplicas, semilla 629, remuestreando los municipios del held-out con los modelos ya ajustados.
- **p unilateral:** proporción de réplicas con ΔLL ≤ 0.
- **Holm con m = 2:** se aplica a M_mun y M_micro, con α = 0,05.

**Cómo se clasifica cada variable:**

| Clase | Condición |
|---|---|
| **Mejora** | IC95 > 0 y pasa Holm |
| **No mejora** | IC95 incluye 0 con estimación ≤ 0, o IC95 < 0 |
| **No concluyente** | Estimación > 0, pero el IC95 incluye 0 o no pasa Holm |

## Resultado de P-A2

**Guarda.** Si la correlación de Spearman entre `F_torr` y `pend_mun` es mayor que 0,9, la prueba es **no discriminante** y no cuenta.

**No evaluable** si ocurre cualquiera de estas dos cosas:
- el held-out tiene menos de 20 días-evento;
- hay menos de 10 municipios con al menos un evento en el held-out.

En los demás casos:

| M_micro | M_mun | P-A2 |
|---|---|---|
| Mejora | No mejora | **Se cumple** |
| Mejora | Mejora | **Falla** (la escala no importa) |
| No mejora | No mejora | **Falla** (ninguna variable aporta) |
| No mejora | Mejora | **Falla** (al revés de lo predicho) |
| No concluyente | Cualquiera | **No concluyente**: no cuenta a favor |
| Mejora | No concluyente | **No concluyente**: no cuenta a favor |

Las acciones para cada combinación con P-A1 están fijadas en `docs/investigacion/TEORIAS_CANDIDATAS.md`.

## Poder esperado

Con 26 días-evento en el held-out, el poder es bajo. El resultado más probable *a priori* es "no concluyente". Se declara antes de correr.

## Limitaciones

- El DSM de 30 m eleva la superficie en zonas urbanas.
- Los ríos grandes que entran al recorte desde afuera pueden quedar con una acumulación subestimada (se mitiga con los 15 km de ampliación).
- Las microcuencas cortadas por el borde del recorte pueden tener un Tc subestimado.
- La UNGRD tiene sesgo de reporte (teoría C).
- CHIRPS no resuelve lluvias subdiarias.
