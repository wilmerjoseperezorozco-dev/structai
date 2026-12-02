# Prerregistro #334: búsqueda de columna extendida en el optimizador 3D

Fijado el 2026-12-02, **antes** de correr la población. Ningún edificio de la población se ha corrido con el código nuevo. Solo existen las pruebas unitarias, que usan un motor falso.

## Cambio que se mide

`optimizar_edificio_3d.optimizar`, para cada (h, Δ):

- **Antes (#324):** se probaban la columna mínima por deriva y hasta `PASOS_EXTRA = 4` tamaños más. Si ninguno cumplía, ese (h, Δ) se descartaba.
- **Ahora:**
  - se prueban al menos esos 5 tamaños;
  - se sigue subiendo c mientras la gravedad del diseño baje. La gravedad es el número de fallas y la peor razón biaxial de las columnas que fallan;
  - la búsqueda para tras `PACIENCIA = 3` tamaños seguidos sin mejora, o al llegar a 1.500 mm;
  - si para por paciencia sin diseño, el (h, Δ) queda con `busqueda_incompleta=True`.
- En cada (h, Δ) se sigue tomando el **primer** tamaño que cumple. Por eso cada (h, Δ) que ya era factible en #324 da el mismo diseño. Solo se agregan (h, Δ) que antes se descartaban.

## Población, brazos y referencia

- **Población:** los mismos 25 edificios de #324: 11 del grupo falla y 14 del grupo cambia.
- **Brazos:** los mismos dos, `sin_viento` y `W36D` (casos 1–4).
- **Referencia:** `data/memorias_sinteticas/f1_324/brazos.csv`, el resultado de #324 con el código anterior.
- **Script:** `scripts/memorias_sinteticas/viento_334.py`.
- **Piloto:** un edificio distinto de 1729, solo para comprobar que el script funciona.

## Predicciones

| Id | Métrica | Predicción |
|---|---|---|
| **P1** (control de código) | Corridas más caras que en #324 | **0/50**. Es consecuencia lógica del cambio: si alguna sube, hay un error |
| P2 | `sin_viento` con las mismas secciones que en #324 | ≥ 23/25 |
| **P3** (primaria) | 1729 con W36D | costo ≤ **500,7 M COP**, el diseño solo-columna 700/550/600 que encontró la sensibilidad de #333 con PASOS_EXTRA = 20. En #324 costaba 504,4 M |
| P4 | Corridas W36D más baratas que en #324 | entre 1 y 5 de 25 |
| P5 | Mayor reducción de costo en una corrida | no más de 3 % |
| R1 | Grupo falla: diseño encontrado con W36D | 11/11 |
| R2 | Grupo falla: sobrecosto de W36D frente a `sin_viento`, con el mismo criterio de #324 | la mediana sigue entre +2 % y +15 % |
| R4 | Grupo falla: sube la columna inferior frente a `sin_viento` | **9/11**. 1729 pasa de la solución con viga a la de columna |
| P6 | Evaluaciones de diseño en total, frente a #324 (3.467) | razón ≤ 2,0 |
| P7 | Corridas con al menos un (h, Δ) de búsqueda incompleta | ≤ 10/50 |

## Reglas

- Los criterios no cambian después de ver los resultados. Las desviaciones se reportan por id.
- Si R1, R2 o R4 cambian de veredicto frente a #324, se corrige `RESULTADOS_324_REDIMENSIONAR_VIENTO.md` con una nota fechada, sin borrar lo anterior.
- Se revisa #324-C H3, la lectura de "resuelto con viga".
- Que el diseño sea el "óptimo" quiere decir que es el óptimo de esta rejilla con esta heurística, no el diseño de un ingeniero.
- **Un optimizador propone; el ingeniero firma.**
