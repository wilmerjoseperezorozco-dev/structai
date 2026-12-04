# F2 de #490: sustituto ML de la capacidad de columna — resultado negativo

Generado a partir de `f2_sustituto.json` (script `f2_sustituto.py`). Las definiciones operativas de H3 se fijaron en #490 antes de correr.

**H3** se cumple en una familia si se dan las tres cosas:
- error p95 ≤ 2 %;
- aceleración de extremo a extremo ≥ 10×;
- resultados idénticos en 100 casos de `optimo()`.

| Familia / forma | Error p50 | Error p95 | Error máx. | Fórmula (µs/eval.) | Sustituto (µs/eval.) | Acel. vs `optimo()` | Acel. vs directo justo | Idénticos | H3 |
|---|---|---|---|---|---|---|---|---|---|
| acero_laminado / perfil_i | 0.08% | 0.29% | 0.9% | 18 | 1.8 | 3.9× | 0.87× | 100/100 | no |
| acero_laminado / tubo_circular | 0.06% | 0.24% | 2.2% | 11 | 2.0 | 3.0× | 0.74× | 100/100 | no |
| acero_laminado / tubo_rectangular | 0.06% | 0.24% | 2.9% | 12 | 1.8 | 3.5× | 0.86× | 100/100 | no |
| cfst / tubo_circular | 0.12% | 0.60% | 3.7% | 9 | 1.7 | 4.6× | 0.77× | 100/100 | no |
| cfst / tubo_rectangular | 0.08% | 0.38% | 1.9% | 10 | 2.1 | 5.5× | 0.77× | 100/100 | no |
| madera / rectangular | 0.02% | 0.08% | 1.2% | 8 | 1.6 | 3.4× | 1.11× | 100/100 | no |
| guadua / culmos | 0.29% | 1.85% | 12.4% | 10 | 3.0 | 5.0× | 1.80× | 100/100 | no |
| concreto / rectangular | 0.21% | 0.93% | 2.7% | 46 | 3.8 | 5.4× | 2.69× | 100/100 | no |

## Lectura

- **H3 se rechaza en las 8 familias y formas.** Según el preregistro, la F2 **se descarta**: el sustituto no entra a `src/`.
- **La precisión sí se alcanza.** Con 20 000 muestras, el p95 queda entre 0,08 % y 1,85 %. Pero un modelo que reproduce bien la fórmula no sirve si no es más rápido que ella.
- **La velocidad no alcanza.**
  - Contra `optimo()` se obtiene de 3× a 5,5×. Parte de esa ventaja no es del ML: `optimo()` reconstruye la rejilla de candidatos en cada llamada, y la variante con sustituto la reutiliza.
  - Contra un directo justo, que también reutiliza la rejilla y para en el primer factible, el sustituto es **más lento** (0,7× a 0,9×) en acero y CFST. En madera es casi igual (1,1×), en guadua llega a 1,8× y en concreto a 2,7×.
  - Las fórmulas cerradas de la norma ya cuestan unos 10 µs, y verificar con la fórmula es obligatorio.
- **La predicción propia se cumplió:** en las familias de fórmula cerrada no se llega a 10×. Concreto, donde la curva de interacción es lo más costoso, tampoco llega.
- **Mejor camino para acelerar:** vectorizar la fórmula directa con numpy, que evalúa todos los candidatos a la vez y sigue siendo exacta. El ML no hace falta para esto.

## Declaraciones (cambios después de ver resultados)

1. Tras el piloto con N = 2 000 se vectorizó el cálculo de los rasgos del sustituto: se calculan una vez por candidato y solo cambia K·L. No se tocaron el modelo, los datos ni los criterios.
2. En concreto, el arnés comparaba candidatos con βdns = 0,6 fijo, mientras `optimo()` usa el βdns del caso. Eso daba 87/100 idénticos y una aceleración inflada de 12,5×. Se corrigió el arnés, no el modelo, y se repitió solo concreto: 100/100 idénticos y 5,4×. El resultado de H3 no cambia.

## Qué queda útil

- Los rasgos de cada candidato (`_Cand.rasgos`) y el arnés de medición sirven para la F3: el modelo de residuo sobre ensayos. Esa fase sigue bloqueada hasta tener datos con licencia o ensayos propios.
- La capacidad que se entrega sigue siendo la de la fórmula de la norma.
