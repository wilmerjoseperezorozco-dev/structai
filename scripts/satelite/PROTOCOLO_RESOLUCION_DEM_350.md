# Preregistro: sensibilidad a la resolución del DEM, 90 m → 30 m (#350), 2026-11-28

Este documento se fija **antes** de calcular cualquier variable a 30 m. Si algo cambia, se agrega como enmienda fechada
al final, sin borrar lo de arriba.

## Por qué

En #349, la susceptibilidad a movimientos en masa generaliza mal **dentro de los Andes**: la mediana del AUC en
departamentos no vistos es 0,657, y Cundinamarca queda en 0,56. Una explicación plausible es que el relieve a unos
90 m no distingue qué ladera falla.

Para ingeniería esto importa: ubicar vías, acueductos y proyectos en ladera exige discriminar dentro de un
departamento andino, no entre regiones.

## Fase 1 (confirmatoria): susceptibilidad andina a 30 m frente a 90 m

**Muestras.** Son las mismas de #349 (`susceptibilidad_muestras_wc.csv`, regenerada en #349, sin versionar).
- Se usan los puntos de los departamentos evaluables de las regiones **Caribe, Andina y Pacífica**, que son las que
  tienen teselas de 30 m descargadas.
- **Se excluyen la Orinoquía y la Amazonía**, porque no tienen teselas a 30 m.

**Variables a 30 m.**
- Fuente: teselas Copernicus GLO-30 completas, **sin agregar**.
- Pendiente (%), curvatura (laplaciano ×100) y elevación en el píxel del punto.
- Mismas fórmulas que `muestrear_susceptibilidad.py`: gradiente centrado, con el tamaño de píxel según la latitud.

**Variables a 90 m.** Son las de la muestra de #349 (promedio de bloques de 3×3).

**Pareo.**
- Se usan solo los puntos que tienen valor en las dos resoluciones.
- El resto de las variables (edad geológica, distancia a falla, cobertura y lluvia) es idéntico.

**Modelos.** Son G1 (principal) y B0 de H6/#349, con los mismos hiperparámetros, en dos versiones:
- **M90:** con pendiente y curvatura a 90 m;
- **M30:** con pendiente y curvatura a 30 m.

**Validación.**
- Se deja fuera cada departamento andino evaluable. El modelo se entrena con todos los demás departamentos evaluables
  del Caribe, la Región Andina y el Pacífico.
- M90 y M30 se entrenan y se prueban sobre **exactamente los mismos puntos**.

**Hipótesis R1 (única confirmatoria de esta fase).**
- Estadístico: Δ = AUC(G1-M30) − AUC(G1-M90), agrupando las predicciones fuera de pliegue de los departamentos
  andinos.
- IC95 % por bootstrap de departamentos andinos (2 000 réplicas, pareado).
- **Se cumple** si el límite inferior del IC es > 0.
- **Mejora útil para ingeniería** si, además, Δ ≥ 0,02. Ese umbral se fija ahora.

**Descriptivos.**
- Δ por departamento andino, para G1 y B0.
- Mediana de los AUC andinos en M30 frente a M90.
- Δ en el Caribe y el Pacífico, con los mismos modelos y como departamentos dejados fuera.
- Fracción de puntos andinos con cobertura arbórea (WorldCover 10). El DSM a 30 m puede reflejar el dosel.

## Fases 2 a 4 (después; cada una con su propia enmienda antes de calcular)

| Fase | Hipótesis | Lo que se espera de 30 m |
|---|---|---|
| 2 | V1 (`RESULTADOS_V1.md`): exposición vial con HAND | El HAND de 90 m no distingue llanura de valle encajonado |
| 3 | Sesgo de reporte (`RESULTADOS_SESGO_REPORTE.md`) | Diques y ciénagas del Caribe |
| 4 | Índice vial (`RESULTADOS_INDICE_VIAL.md`) | **Declarado ahora:** probablemente no cambie, porque su resultado falló sobre todo por falta de variación (93–96 % de los municipios con evento), no por el DEM. Se corre solo como control. |

**Corrección por comparaciones múltiples.** El issue #350 decía "Holm sobre las 3". Se cambia antes de ver datos:
- la fase 1 es la confirmatoria principal, a α = 0,05;
- las fases 2 a 4 llevan Holm entre ellas.

## Limitaciones declaradas

1. **Sesgo del DSM.** Copernicus es un modelo de superficie. A 30 m, la pendiente en zonas de bosque o urbanas puede
   reflejar el dosel o los techos y no el terreno. Esto podría hacer que los 30 m **no** mejoren aunque el terreno
   real sí importe.
2. **Ubicación del inventario.** Los puntos del SIMMA tienen error de ubicación desconocido, quizás de cientos de
   metros en registros antiguos. Si es mayor que 30 m, la mejora de resolución se diluye.
3. **Resto de las variables.** Siguen a escala nacional: geología 1:1 000 000 y lluvia municipal.
4. **No es un mapa de amenaza.** Orienta y no autoriza.

## Salidas

- `dem30_variables.py`: muestreo a 30 m.
- `resolucion_dem_350.py`: análisis.
- `resolucion_dem_350.json`.
- `RESULTADOS_RESOLUCION_DEM_350.md`.
