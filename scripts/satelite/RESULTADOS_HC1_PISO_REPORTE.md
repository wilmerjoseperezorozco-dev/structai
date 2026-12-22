# HC1: ¿el reporte de emergencias tiene un piso más alto donde hay menos capacidad?

Preregistro: issue #1398, publicado el 2026-12-22 antes de calcular. Código: `hc1_piso_reporte.py`; salida: `hc1_piso_reporte_resultados.json`.

**Veredicto: NO CONFIRMADA.** Se exigía que se cumplieran las dos partes y solo se cumple una.

| Parte | Qué mide | Resultado por desviación estándar de X | Criterio | ¿Cumple? |
|---|---|---|---|---|
| HC1a | Eventos con 5 familias o menos, entre 10.767 eventos de 945 municipios | OR 0,94 [0,85; 1,03] | ≤ 0,90 y límite superior < 1 | No |
| HC1b | Incendios estructurales reportados (2.218) en 1.099 municipios, 627 con cero | IRR 0,66 [0,57; 0,77] | ≤ 0,90 y límite superior < 1 | Sí |

X es el porcentaje de viviendas SISBEN con material vulnerable, un indicador indirecto de capacidad.

## Qué se puede decir
- Los eventos reportados no son claramente más grandes donde hay más vivienda vulnerable. El signo es el previsto, pero el efecto es pequeño y el intervalo incluye «ningún efecto».
- Se reportan cerca de un tercio menos incendios estructurales por vivienda muestreada por cada desviación estándar de X, aunque ahí el material es más frágil.

## Qué no se puede decir
- HC1b sola **no prueba** subregistro: menos densidad urbana, menos redes de gas y energía o menos bomberos darían lo mismo.
- La predicción escrita antes de calcular decía que HC1a se cumpliría y HC1b era incierta. Falló en la primera.

## Lectura para la teoría C
Es el segundo resultado propio que no la apoya, después de `DVT-SESGO-REP` (6 % de atenuación). Para seguir haría falta una medida directa de capacidad, como bomberos por municipio, en un preregistro nuevo.

## Método
Logística con tipo de evento, año, departamento y ln(viviendas de la muestra), y errores agrupados por municipio. Binomial negativa con departamento, exposición = viviendas de la muestra y errores robustos. Los estimadores son propios; `--probar` los contrasta con datos simulados (cobertura del IC 95 % de la binomial negativa: 94 % en 200 réplicas). Quedaron fuera 169 eventos sin código de municipio y, en HC1a, un departamento sin variación en Y.
