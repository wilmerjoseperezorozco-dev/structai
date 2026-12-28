# Versión de la masa sísmica: resultados anteriores a diciembre de 2026

El 2026-12-21 se corrigió la masa sísmica del motor de pórticos. Los experimentos de esta lista se corrieron **antes** y no se han repetido. Sus cifras siguen siendo las que se obtuvieron con la versión de entonces; no describen el motor actual.

## Qué cambió

| Cambio | Edificio 3D | Pórtico 2D |
|---|---|---|
| El cortante basal usa la masa total de la estructura (NSR-10 A.4.3): faltaba la mitad inferior de las columnas del primer piso | #1049, PR #1353 | #1352 |
| El nodo maestro de cada diafragma está en el centro de masa, no en el centro geométrico | #1050, PR #1353 | No aplica |
| El diseño por pisos suma el 25 % de la carga viva en depósitos y bodegas | No aplica (ya lo hacía) | #1352 |

## Cuánto cambia

- **3D**, seis edificios de 3 y 5 pisos y tres de uno: el cortante basal sube de 1,7 % a 3,4 % en los de 3 y 5 pisos, y de 9 % a 11 % en los de uno. En plantas muy desiguales la deriva puede bajar, porque cambia la clasificación por torsión.
- **2D**, 24 pórticos de 1 a 5 pisos rediseñados: el peso sube de 2,3 % a 11,8 %; el costo del óptimo no cambia en la mediana y sube como máximo 3,8 %; en 6 de 24 cambia la sección óptima.

## Experimentos afectados

| Id | Hipótesis | Veredicto registrado | Resultados |
|---|---|---|---|
| RVI-F2-275 | Subrogados entrenados con memorias sintéticas y guardia de reparación | CONFIRMADA | [RESULTADOS_F2_SUBROGADOS.md](RESULTADOS_F2_SUBROGADOS.md) |
| RVI-F3-275 | Confiabilidad bajo gravedad de pórticos NSR-10 (β ≥ 3,8) | CONFIRMADA | [RESULTADOS_F3_CONFIABILIDAD.md](RESULTADOS_F3_CONFIABILIDAD.md) |
| RVI-F3B-275 | Confiabilidad sin censura: dispersión de β entre zonas y alturas | CONFIRMADA | [RESULTADOS_F3B_SIN_CENSURA.md](RESULTADOS_F3B_SIN_CENSURA.md) |
| RVI-292-UMAX | Adoptar u_máx = 0,90 bajo gravedad como valor por defecto en zona baja | NO_CONFIRMADA | [RESULTADOS_292_RESERVA_ZONA_BAJA.md](RESULTADOS_292_RESERVA_ZONA_BAJA.md) |
| RVI-292A-VIGAS | Margen u_máx = 0,90 solo en vigas de zona baja sube β sin sobrecosto | CONFIRMADA | [RESULTADOS_292A_MARGEN_VIGAS.md](RESULTADOS_292A_MARGEN_VIGAS.md) |
| RVI-292W-VIENTO | El viento B.6 no cambia el refuerzo de pórticos de zona baja con losa | CONFIRMADA | [RESULTADOS_292W_VIENTO_ZONA_BAJA.md](RESULTADOS_292W_VIENTO_ZONA_BAJA.md) |
| RVI-242-ALTURA | El viento B.6 método general cambia el refuerzo de edificios que no son bajos | CONFIRMADA | [RESULTADOS_242_VIENTO_ALTURA.md](RESULTADOS_242_VIENTO_ALTURA.md) |
| RVI-322-TORSION | Los casos 2-4 de viento cambian el refuerzo | CONFIRMADA | [RESULTADOS_322_VIENTO_TORSIONAL.md](RESULTADOS_322_VIENTO_TORSIONAL.md) |
| RVI-323-GF | El factor de ráfaga Gf es poco sensible al amortiguamiento y al periodo | NO_CONFIRMADA | [RESULTADOS_323_SENSIBILIDAD_GF.md](RESULTADOS_323_SENSIBILIDAD_GF.md) |
| RVI-324-REDIM | Redimensionar por viento encuentra diseño en todos los que fallan | CONFIRMADA | [RESULTADOS_324_REDIMENSIONAR_VIENTO.md](RESULTADOS_324_REDIMENSIONAR_VIENTO.md) |
| RVI-324C-CIM | La cimentación de los edificios redimensionados por viento | NO_CONFIRMADA | [RESULTADOS_324C_CIMENTACION_VIENTO.md](RESULTADOS_324C_CIMENTACION_VIENTO.md) |
| RVI-333-H5H6 | Costo real de la transición de cimentación | CONFIRMADA | [RESULTADOS_333_H5_H6.md](RESULTADOS_333_H5_H6.md) |
| RVI-333-H7H8 | Qué explica que las zapatas no quepan | NO_CONFIRMADA | [RESULTADOS_333_H7_H8.md](RESULTADOS_333_H7_H8.md) |
| RVI-334-BUSQ | Búsqueda de columna extendida en el optimizador 3D | CONFIRMADA | [RESULTADOS_334_BUSQUEDA_EXTENDIDA.md](RESULTADOS_334_BUSQUEDA_EXTENDIDA.md) |

También usó el peso anterior `packages/motor-columnas/validacion/h1_esbeltez_porticos.py` (pórticos 2D, #490).

## Cómo leerlos

- **Los veredictos no se cambian ni se confirman.** Con más sismo, los elementos diseñados resisten algo más: es de esperar que los de confiabilidad bajo gravedad no empeoren y que el viento gobierne en menos casos. Es un razonamiento, no una medición.
- **Subrogados (RVI-F2-275):** entrenados con diseños de la versión anterior. No se deben usar para el motor actual sin reentrenar.
- **Advertencias de viento de la API:** los porcentajes que citan (#242, #323) son de la versión anterior.
- Quien repita uno de estos experimentos anota aquí la fecha, el commit y si el veredicto se mantuvo.

## Repeticiones

- **2026-12-27, F3b (RVI-F3B-275), rama de #307 sobre el commit 06e9dd18.** De 1.348 edificios, 294 ya no cumplen con la geometría del corpus. En los demás la mediana de β sube de 6,13 a 6,25. **Veredicto no
  reevaluado:** su puerta de calidad depende del Monte Carlo de la F3, que no se ha repetido. Detalle en [RESULTADOS_307_APRENDIZAJE_ACTIVO.md](RESULTADOS_307_APRENDIZAJE_ACTIVO.md).
- **2026-12-27, F3 y F3b (RVI-F3-275 y RVI-F3B-275), con los 2.048 edificios optimizados otra vez.** H-F3a, H-F3b-1 y H-F3b-2 se mantienen. **H-F3b-3 ya no se sostiene:** en zona baja, los edificios altos tenían más
  β porque salían sobredimensionados. Detalle en [RESULTADOS_307B_CORPUS_Y_FORM.md](RESULTADOS_307B_CORPUS_Y_FORM.md).
