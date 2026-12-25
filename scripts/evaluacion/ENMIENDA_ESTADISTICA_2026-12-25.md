# Enmienda al análisis estadístico retroactivo (#864, #960, #988, #994)

`analisis_estadistico_retroactivo_resultados.json` se volvió a generar con los mismos CSV y la misma semilla.

- **p-valores (#864).** Se guardaban con seis decimales y tres salían como 0. Ahora llevan seis cifras significativas (por ejemplo 5,0 × 10⁻¹⁰).
- **Faltantes por tipo de pregunta (#864).** Las cinco pruebas son una familia exploratoria con corrección de Holm. Donde hay celdas
  esperadas menores de 5 se usa un p de permutación (9999 barajadas). Todas siguen siendo significativas (p de Holm ≤ 0,0016).
- **Intervalos de ancho cero (#960).** Con un solo dato, o con todos iguales, el intervalo es nulo y `ic_metodo` dice `no_estimable`. En el
  desglose por título había varios «[1,0; 1,0]» que parecían precisión perfecta.
- **Holm (#988).** Una hipótesis sin p sigue contando en el tamaño de la familia. En este análisis todas tenían p: nada cambia.
- **Pocos grupos (#994).** El intervalo por título usa 18 o 19 grupos y queda marcado `fiable: false`. En la simulación
  (`cobertura_clusters_994.json`) un intervalo del 95 % cubre en realidad:

  | Grupos | 2 | 3 | 5 | 10 | 20 | 30 | 50 |
  |---|---:|---:|---:|---:|---:|---:|---:|
  | Cobertura (%) | 48–51 | 73–75 | 82–84 | 88–90 | 91–94 | 92–94 | 93–94 |

- **Empates.** Las diferencias menores que 10⁻¹² ahora son empates. Antes, un residuo de redondeo contaba como mejora o empeoramiento.
  Afecta a `answer_relevancy` en tres comparaciones; ninguna era ni pasa a ser significativa.
