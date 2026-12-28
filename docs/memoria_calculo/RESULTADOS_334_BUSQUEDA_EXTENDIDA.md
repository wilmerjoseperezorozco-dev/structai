# Resultados #334: búsqueda de columna extendida en el optimizador 3D

> Corrido con la masa sísmica anterior al 2026-12-21. Qué cambió y cómo leer estas cifras: [VERSION_MASA_SISMICA.md](VERSION_MASA_SISMICA.md).

- **Prerregistro:** [`PRERREGISTRO_334_BUSQUEDA_EXTENDIDA.md`](PRERREGISTRO_334_BUSQUEDA_EXTENDIDA.md), publicado en #334 (comentario 7345483436) antes de correr.
- **Corrida:** 50 optimizaciones (25 edificios × 2 brazos), 0 errores, 42 min.
- **Datos:** `data/memorias_sinteticas/f1_334/`. La referencia es `f1_324/`.

## Veredictos: 8 se cumplen y 2 quedan refutadas

| Id | Resultado | Predicción | Veredicto |
|---|---|---|---|
| P1 | Corridas más caras que en #324: **0/50** | 0/50 | **se cumple** |
| P2 | `sin_viento` igual que en #324: **25/25** | ≥ 23/25 | **se cumple** |
| **P3** | 1729 con W36D: **700/550/600, 500.738.467 COP** | ≤ 500,7 M (el diseño 700/550/600 de #333) | **se cumple**. Es el mismo diseño de la referencia; los 500,7 M del prerregistro eran ese costo redondeado |
| P4 | Corridas W36D más baratas que en #324: **2** (898 y 1729) | entre 1 y 5 | **se cumple** |
| P5 | Mayor reducción: **−8,3 %** (898) | no más de 3 % | **refutada** |
| R1 | Grupo falla con diseño encontrado: **11/11** | 11/11 | **se cumple** |
| R2 | Sobrecosto del grupo falla: mediana **+8,2 %**, rango [+1,5; +11,9 %] | mediana entre +2 y +15 % | **se cumple** |
| R4 | Sube la columna inferior: **9/11** | 9/11 | **se cumple** |
| P6 | Evaluaciones de diseño: 4.518 frente a 3.467 (**×1,30**) | ≤ 2,0 | **se cumple** |
| P7 | Corridas con algún (h, Δ) de búsqueda incompleta: **48/50** | ≤ 10/50 | **refutada** |

## Qué cambió

| id | #324 (c inf / c sup / h viga, mm) | #334 | Costo |
|---|---|---|---|
| 898 W36D | 800/650/**850** | 800/650/**800** | **−8,3 %** |
| 1729 W36D | 600/450/650 | **700/550**/600 | −0,7 % |

Las otras 48 corridas no cambian de diseño.

## Lectura

1. **El corte de PASOS_EXTRA = 4 sí escondía diseños más baratos.** 898 era el peor caso de #324 (+18,0 %) y baja a +8,2 %. Con h = 800, su columna factible estaba a más de 4 pasos de la mínima por deriva; el optimizador anterior descartaba esa viga y subía a 850. Por eso el rango del sobrecosto por viento se estrecha de [+1,5; +18,0 %] a **[+1,5; +11,9 %]**.
2. **Mi P5 falló porque solo miré 1729.** Ese era el único caso conocido (−0,7 %) y supuse que los demás serían parecidos. 898 ahorra 12 veces más.
3. **Con P7 no entendí la heurística.** Casi todas las corridas tienen algún (h, Δ) donde la búsqueda paró por paciencia: en promedio 6 a 14 de 20. Con h baja y viento, la columna nunca llega a cumplir y la gravedad deja de bajar. La marca `busqueda_incompleta` es correcta, pero aparece tanto que no sirve como alerta por sí sola. Lo que sí informa es que ningún diseño mejor apareció en las corridas sin cambios. Aun así, no se puede afirmar que no exista: la búsqueda no llega a 1.500 mm en esos (h, Δ).
4. **Costo de cómputo:** ×1,30 en evaluaciones de diseño. Es aceptable.

## Efecto en #324 y #324-C

- **#324:** ningún veredicto cambia. R2 sigue dentro de lo predicho, con un rango menor, y R4 pasa de 8/11 a 9/11. Se agregó una nota fechada a `RESULTADOS_324_REDIMENSIONAR_VIENTO.md`.
- **#324-C H3:** los "resueltos solo con viga" pasan de 3 a **2** (1290 y 1762); 1729 se resuelve con columna. H3 ya era exploratoria con n = 3. Con n = 2 no se puede leer nada sobre luces ni esbeltez. 898 y 910 suben viga y columna.

## Limitaciones

- La búsqueda sigue siendo una heurística. Con `PACIENCIA = 3` puede parar antes de un diseño factible si la gravedad sube y baja. Que P7 haya salido así lo hace probable en algunos (h, Δ), y no se midió cuántos diseños se pierden.
  - **Prueba pendiente:** correr con paciencia infinita, hasta 1.500 mm, en los 11 del grupo falla. Eso da el óptimo exacto de la rejilla.
- Costo directo de vigas y columnas, sin cimentación.
- **Un optimizador propone; el ingeniero firma.**
