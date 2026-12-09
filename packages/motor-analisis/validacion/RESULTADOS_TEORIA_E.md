# Resultados de la teoría E (#642): rigidez relativa losa–muro — **E1 y E2 SE CUMPLEN**

**Prerregistro:** [`PRERREGISTRO_TEORIA_E.md`](PRERREGISTRO_TEORIA_E.md), publicado en #642 antes de generar el held-out.

**Código:** `teoria_e_rigidez.py`, congelado en el commit del prerregistro. Se corrió una sola vez, el 2026-12-09, en 613 s.

**Datos:** `teoria_e_resultados.json`, con 864 edificios nuevos (1 728 pares edificio-dirección), de los cuales 514 tienen error ≥ 5 %.

## Veredicto

| Predicción | Criterio | Resultado | ¿Cumple? |
|---|---|---|---|
| **E1**, el parámetro dominante decide | AUC ≥ 0,90 | **0,951**, IC95 [0,942; 0,960] | Sí |
| | Límite inferior del IC95 > 0,85 | 0,942 | Sí |
| | Exactitud balanceada con el R* fijo (0,010704) ≥ 0,80 | **0,872** (sensibilidad 0,870, especificidad 0,874) | Sí |
| **E2**, no inferior al cociente de la norma con el modelo de elementos finitos | Límite inferior del IC95 de ΔAUC > −0,03 | ΔAUC −0,008, IC95 [−0,019; +0,002] (AUC de la norma con el modelo: 0,959) | Sí |

**La teoría E queda corroborada en su forma débil, no validada.** Un número que se calcula a mano, sin el modelo semirrígido, decide igual de bien que el cociente que exige ese modelo. Además lo hizo en edificios con espesores de muro (0,15 y 0,30 m) y rigideces de losa (0,35·Ec y 0,70·Ec) que nunca se habían simulado.

La forma fuerte ("parámetro único") ya estaba refutada en la muestra y no se volvió a probar.

## Descriptivo (no cambia el veredicto)

**El umbral de la norma frente al de la teoría.**
- De los 514 pares con error ≥ 5 %, el umbral R* marca **447**.
- La regla de A.3.6.7.2 (a) con cociente > 2 (primer procedimiento, p. A-47) marca solo **32**.
- R* tiene 153 falsas alarmas de 1 214 negativos.
- El criterio del 5 % es el de este estudio, no el de la norma. El segundo procedimiento de A.3.6.7.2 (a), que compara con los elementos verticales, no se evaluó.

Sensibilidad y especificidad por grupo:

| Grupo | Sensibilidad | Especificidad |
|---|---|---|
| tw = 0,15 m | 0,84 | 0,91 |
| tw = 0,30 m | 0,90 | 0,84 |
| fe = 0,35 | 0,88 | 0,85 |
| fe = 0,70 | 0,85 | 0,89 |
| Extremos | 0,97 | 0,86 |
| Extremos + centro | 0,94 | 0,89 |
| **Núcleo** | **0,76** | 0,87 |
| Solo muros | 0,85 | 0,88 |
| Pórtico + muros | 0,89 | 0,87 |

**El punto débil es el núcleo.** La viga equivalente con voladizos representa peor la losa alrededor de un núcleo central. Ahí R_piso deja pasar uno de cada cuatro casos con error.

## Consecuencia, según la tabla prerregistrada

1. Se registra en `registro_hipotesis` como `RVI-TEORIA-E-642`.
2. Se puede **proponer**, en un PR aparte y con aprobación, una comprobación previa en motor-analisis: si R_piso > R*, el motor recomienda el modelo semirrígido. Sería una advertencia, nunca una autorización. No se integra nada en este PR.
3. Antes de generalizar hay que probarla en plantas irregulares y con núcleos reales.

**Límites:**
- Plantas rectangulares regulares de 3 vanos en X y muros de un vano.
- Análisis lineal, sin torsión accidental.
- Ningún resultado dice que un edificio sea seguro.

## Fe de erratas (2026-12-09, encontrada al preparar E3)

`teoria_e_rigidez.soportes` corría un vano la posición de los muros en dos casos con carga en X:
- en el núcleo, con ny impar (por ejemplo, ny = 5: usaba y = L…2L en vez de 2L…3L);
- en el muro central de extremos + centro, con ny par.

El modelo de elementos finitos sí tenía los muros en su lugar; el error solo afectaba el cálculo a mano de R_piso.

**El veredicto preregistrado de E1 y E2 no cambia,** porque se juzga el código congelado.

Con la regla corregida (`teoria_e3_irregular.r_piso_general`, que lee la posición real de los muros), el análisis **exploratorio** sobre el mismo held-out da:

| | Código congelado | Regla corregida, R* congelado | Regla corregida, R* reajustado (0,008451) |
|---|---|---|---|
| AUC | 0,951 | 0,960 | 0,960 |
| Sensibilidad / especificidad | 0,870 / 0,874 | 0,831 / 0,914 | 0,879 / 0,900 |
| Núcleo: AUC / sensibilidad | — / 0,76 | 0,985 / — | 0,985 / 0,80 |

Parte de la debilidad que se vio en el núcleo venía de este error. La prueba E3 (`PRERREGISTRO_TEORIA_E3.md`) usa la regla corregida y el R* reajustado.
