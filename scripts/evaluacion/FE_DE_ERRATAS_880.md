# Fe de erratas: signo del tamaño de efecto en las fases 3a, 3b, 3c y 4b (#880)

Los cuatro scripts calculaban `r = 1 − 2U/(n_x·n_y)`. SciPy devuelve la U de la primera muestra, así que esa fórmula da el signo contrario
al de la hipótesis «x mayor que y». Ahora los cuatro usan `_efecto.rank_biserial`, con r > 0 si x tiende a ser mayor.

Recalculado con los datos crudos versionados (`fase*_resultados.json`), sin consultar la base:

| Fase | Contraste | p (una cola) | r que imprimía el script | r correcto |
|---|---|---:|---:|---:|
| 3a | más impacto por evento con más vivienda vulnerable | 0,00095 | −0,188 | **+0,188** |
| 3b | mayor Aa donde hubo sismo | 0,000013 | −0,356 | **+0,356** |
| 3c | más estaciones donde hay más inundaciones | 0,438 | −0,023 | **+0,023** |
| 4b | más pendiente donde hay más peligros (Perú, n = 25) | 0,171 | −0,231 | **+0,231** |

Los issues #62, #63 y #64 habían publicado los valores 3a, 3b y 3c en positivo o en valor absoluto, así que sus conclusiones no cambian.
Los p-valores tampoco. La fase 3c, además, no corría: le faltaba importar `Counter`.
