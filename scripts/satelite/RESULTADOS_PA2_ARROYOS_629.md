# Resultados P-A2 (#629 A2, teoría candidata A): **FALLA**

- **Prerregistro:** [`PRERREGISTRO_PA2_ARROYOS_629.md`](PRERREGISTRO_PA2_ARROYOS_629.md), publicado en el comentario 7540331969 de #629.
- **Código congelado antes de cruzar datos:**
  - `pa2_ftorr_caribe.py` (6aa08b3);
  - `pa2_analisis.py` (67fd4a6, más la tolerancia numérica en 6b98ebe, probada con datos sintéticos antes de la corrida real).
- **Corrida:** una sola, el 2026-12-09.
- **Datos:**
  - `pa2_ftorr_caribe.json` (195 municipios; uno se reintentó tras un error de red del DEM, sin cambios de código);
  - `pa2_resultados.json`.

## Controles previos

| Control | Valor | Umbral | Estado |
|---|---|---|---|
| Spearman(`F_torr`, `pend_mun`) | 0,861 | > 0,9 la deja no discriminante | Discrimina (por poco) |
| Días-evento en el held-out | 26 | ≥ 20 | Evaluable |
| Municipios con evento en el held-out | 20 | ≥ 10 | Evaluable |
| Convergencia de M0, M_mun y M_micro | Sí, los tres | — | OK |

## Resultado (held-out 2023–2024)

| Modelo | ΔLL frente a M0 | IC95 (bootstrap por municipio) | p unilateral | Umbral de Holm | Clase |
|---|---|---|---|---|---|
| M0 + pendiente municipal | **+7,21** | [2,30; 12,98] | 0,0009 | 0,05 | **MEJORA** |
| M0 + `F_torr` (microcuencas) | **+5,53** | [1,50; 10,40] | 0,0008 | 0,025 | **MEJORA** |

**P-A2: FALLA (las dos variables mejoran).**

La teoría A predecía que solo la variable de microcuencas mejoraría el modelo. En cambio, la pendiente municipal mejora tanto o más: la diferencia entre las dos ΔLL (1,7) es pequeña frente a sus IC.

## Lectura

- **El relieve sí explica las crecientes súbitas** por encima de la exposición a lluvia (P48 ≥ 50 mm) y la población. Ese hallazgo es útil para el módulo territorial, aunque no sea el que predecía la teoría.
- **La escala de la medición no importó aquí.** Delimitar microcuencas torrenciales con el DEM no aportó más que el promedio municipal de pendiente. La condición 2 de la teoría A ("representativa del proceso") **no discriminó** en esta prueba.
- **Limitación honesta:** la correlación de 0,86 quedó cerca de la guarda de 0,9. Las dos variables comparten mucha información, de modo que una diferencia pequeña entre ellas es difícil de detectar con 26 eventos. Esto se declara, pero no cambia el veredicto: la predicción era que la municipal **no** mejoraría, y sí mejoró con IC95 > 0.

## Consecuencia, según la tabla fijada en `docs/investigacion/TEORIAS_CANDIDATAS.md`

La acción final depende de P-A1, todavía pendiente porque la descarga de CHIRPS 1998–2018 no ha terminado:

| P-A1 | Fila aplicable | Acción |
|---|---|---|
| Se cumple (L1A no pasa) | "Ambas mejoran igual" | Publicar el negativo. Reformular la teoría con las condiciones 1 y 3 y una predicción **nueva**. La condición 2 pierde su apoyo empírico. |
| No se cumple (L1A pasa) | "No se cumple / no se cumple" | Teoría A refutada: se registra EN_CONTRA y se publica. Los hallazgos sueltos siguen valiendo. |

En ningún caso la teoría A queda corroborada. No se reinterpreta a posteriori.

Nada de esto toca motores ni producción.
