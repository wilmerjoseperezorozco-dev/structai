# Prerregistro A-v2 (#631): saturación de mecanismos físicos en crecientes súbitas fuera del Caribe

Fijado el 2026-12-09, **antes** de leer cualquier relación entre eventos y relieve fuera del Caribe y antes de calcular F_torr en esas regiones. Código congelado: `av2_ftorr_regiones.py` y `av2_analisis.py`. Lo pidió Wilmer.

## Qué no se toca

- La teoría A sigue **archivada**. Sus resultados (P-A1 en #603 y P-A2 en #637) no se reescriben ni se reinterpretan.
- El held-out del Caribe 2023–2024 queda **cerrado**: no se usa en ninguna parte de esta prueba.

## De dónde sale A-v2 (enmienda exploratoria)

Lo que se aprendió en P-A2, en el Caribe:
- el relieve sí mejora el modelo municipal de crecientes súbitas;
- la pendiente municipal y la fracción en microcuencas torrenciales (F_torr) tienen Spearman 0,86;
- **las dos mejoraron casi por igual.**

**Enunciado de A-v2:**
- Lo que agrega información fuera de muestra es **representar un mecanismo físico**, no el número de variables ni la escala a la que se miden.
- Una vez que un mecanismo está representado por una medida adecuada, una segunda medida del **mismo** mecanismo no agrega información fuera de muestra (**saturación**), aunque esté a la escala "correcta".

**Diferencias con la teoría A:**
- Elimina la condición 2 de A (representatividad o escala), que P-A2 dejó sin apoyo.
- Predice explícitamente que la escala no importa *después* de capturar el mecanismo.

**Qué ya se sabe:** la parte trivial es la multicolinealidad. Para que la prueba no sea trivial:
- se exige Spearman ≤ 0,9 entre las dos medidas (guarda);
- se compara el modelo con las dos medidas contra **la mejor de las dos por separado**.

La hipótesis se formuló **después** de ver P-A2, así que solo cuenta como evidencia lo que salga de datos que no se han visto.

## Datos y auditoría de "virginidad"

| Dato | Fuente | ¿Ya se usó? |
|---|---|---|
| Días-evento de crecientes súbitas y avenidas torrenciales 2019–2024 (Andina, Pacífica, Orinoquía) | `ungrd_emergencias` en Supabase, solo lectura | La relación con el relieve **nunca** se estimó fuera del Caribe. Los registros UNGRD de esas regiones sí entraron en otras preguntas: V1 (vías frente a viviendas dañadas, con el terreno como control), H3 (socavación de puentes) y H5 (hídrico frente a sísmico). Aquí se declara ese uso. |
| Pendiente media municipal | `dem_poligonos_colombia.json` (DEM de 90 m, ya en el repositorio) | Se usó como covariable en V1 y en la susceptibilidad municipal de movimientos en masa, no con crecientes súbitas. |
| F_torr | `av2_ftorr_regiones.py` (Copernicus GLO-30 por red) | **No existe todavía fuera del Caribe.** |
| Lluvia P48 | `chirps_diario_colombia.json` (2019–2024, 1 120 municipios) | Mismo archivo de P-A2. |
| Población | `v1_panel.csv` | Del panel de V1. Faltan 1 municipio andino, 31 de la Pacífica y 30 de la Orinoquía; se excluyen y se declaran. |

**Lo único que miré antes de fijar esto:**
- conteos de días-evento por región y periodo, sin relieve, para fijar las guardas de poder:

  | Región | Calibración | Held-out | Municipios con evento en el held-out |
  |---|---|---|---|
  | Andina | 579 | 261 | 166 |
  | Pacífica | 212 | 64 | 45 |
  | Orinoquía | 162 | 25 | 15 |
  | Amazonía | 27 | 3 | — (no evaluable) |

- la cobertura de los archivos.

**Eventos.** Se toman los pares municipio-día distintos con `evento` en {CRECIENTE SUBITA, AVENIDA TORRENCIAL}, de 2019 a 2024, con un SELECT de solo lectura. Se guardan en `av2_eventos_rapidas.csv` con su SHA-256 **antes** de correr el análisis.

## Modelo (el mismo NB2 de P-A2)

- **M0:** ln μ = a + b·ln(1+E) + c·log_pob + ln(años), donde E = días con P48 ≥ 50 mm.
- **M_mun:** M0 + pendiente media municipal (z).
- **M_micro:** M0 + F_torr (z).
- **M_ambos:** M0 + las dos.

Cada región se calibra con sus datos de 2019–2022 y se evalúa en 2023–2024. Los IC salen de un bootstrap por municipio (10 000 réplicas, semilla 631).

## Predicciones

**PV2-1, el mecanismo existe (región principal: Andina).** M_mun mejora a M0 en el held-out: ΔLL con IC95 > 0 y p unilateral < 0,05.

**PV2-2, saturación.**
- g = [LL(M_ambos) − LL(M_mejor)] / días-evento del held-out.
- M_mejor es el de M_mun o M_micro con mayor log-verosimilitud **en la calibración**, para no elegirlo mirando el held-out.
- δ = **0,05 nats por día-evento**, menos de un cuarto de la ganancia del relieve en el Caribe (0,21–0,28).

| Clase | Condición |
|---|---|
| SATURA | percentil 97,5 de g < δ |
| GANA (refuta) | percentil 2,5 de g > 0 |
| NO CONCLUYENTE | ninguna de las dos |

**Guardas:**
- Spearman(F_torr, pendiente) > 0,9 → NO DISCRIMINANTE (la saturación sería trivial).
- Menos de 20 días-evento en el held-out o en la calibración, o menos de 10 municipios con evento → NO EVALUABLE.

## Veredicto (Andina, principal)

| PV2-1 | PV2-2 | Veredicto |
|---|---|---|
| Mejora | SATURA | **Corroborada en forma débil** (no validada) |
| Cualquiera | GANA | **Refutada:** una segunda medida del mismo mecanismo agrega información |
| No mejora | No GANA | No evaluable: no hay mecanismo que saturar |
| Mejora | NO CONCLUYENTE | No concluyente |

**Réplicas:** Pacífica y Orinoquía se evalúan con las mismas reglas y Holm (m = 2) sobre el p de PV2-1. Amazonía no es evaluable.

**Si se corrobora en Andina:**
- se registra en `registro_hipotesis`;
- se propone una regla ADVERTIR para los modelos territoriales: «antes de agregar una capa, identifique qué mecanismo físico nuevo representa»;
- la generalización fuera de Colombia exige una tercera prueba.

Nada pasa a motores sin aprobación.

## Simulación previa (con datos sintéticos, no reales)

El código se probó con 20 réplicas sintéticas con conteos parecidos a los de la Andina (unos 270 días-evento en el held-out):

| Situación verdadera | Corroborada | Refutada | Otros |
|---|---|---|---|
| Un solo mecanismo, con F_torr como medida ruidosa | 14 | 1 | 5 no evaluables |
| Dos señales distintas | 0 | 14 | 6 no concluyentes |

Primero se había escrito la versión "cada medida sobre la otra" y daba falsas refutaciones (6/20), porque la medida verdadera siempre agrega algo sobre la ruidosa. Se corrigió **antes** de tocar datos reales, comparando contra la mejor medida individual elegida en la calibración.

## Límites

- Datos municipales de reporte (UNGRD): tienen sesgo de reporte (DVT-SESGO).
- DEM de 90 m para la pendiente municipal y de 30 m para F_torr.
- Población de V1.
- Ningún resultado se usa para decir que un lugar es seguro.
