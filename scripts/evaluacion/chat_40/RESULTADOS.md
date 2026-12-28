# Resultado: 23 de 39 respuestas correctas, 11 equivocadas

Corrida del 2026-12-24 con `openai/gpt-oss-120b`, código de `4177622a`. Respuestas en `respuestas.jsonl`, notas y causas en
`calificaciones.json`. La pregunta 6 no se evaluó: necesitaba la base y la corrida es sin red.

| Nota | Respuestas | % | Wilson 95 % |
|---|---|---|---|
| Correcta | 23 | 59 | 43–73 |
| Incompleta | 4 | 10 | 4–24 |
| No responde | 1 | 3 | 0–13 |
| **Equivocada** | **11** | **28** | **17–44** |

**La predicción no se cumplió:** se esperaban de 24 a 30 correctas y no más de 4 equivocadas.

## Causas de los 16 fallos

| Causa | Fallos | Preguntas |
|---|---|---|
| El texto guardado está mal o falta (fórmulas en trozos, raíz perdida, artículo ausente) | 6 | 10, 14, 19, 30, 31, 32 |
| El artículo está partido y solo llegó una parte | 4 | 1, 27, 36, 39 |
| El modelo leyó mal un texto correcto, o lo recortó | 4 | 13, 20, 29, 37 |
| La búsqueda no trajo el artículo | 1 | 21 |
| La norma fue modificada y la base no lo sabe | 1 | 38 |

Diez de 16 vienen de cómo está guardada la norma, no del modelo. En la base, solo 2 de los 1708 fragmentos del Título C conservan el
signo √, y 81 fragmentos de la NSR-10 tienen la fórmula en trozos.

## Las más graves

- **21:** acepta cilindros con el criterio de núcleos (promedio de 85 %, mínimo de 75 %). C.5.6.3.3 exige el 100 % en el promedio de tres.
- **14:** 0.33·f'c en vez de 0.33·√f'c. Con 21 MPa, 4.6 veces el límite real.
- **38:** 3000 m² para supervisión técnica, sin avisar que la Ley 1796 de 2016 lo bajó a 2000 m².

## Notas de la calificación

- **La 32 cambió de nota al revisar:** 38 mm parecía falso contra la clave (51 mm), pero F.3.10.2.2 (d) lo exige para sistemas sísmicos.
  La clave estaba incompleta; queda `incompleta`.
- **La 29 bajó al revisar:** los cuatro casos pedidos están bien, pero agregó un valor falso de la tabla E.1.3-1.
- La 3 y la 40 tienen el valor correcto con el numeral mal citado.
- Calificó quien escribió la clave (Claude, Opus 5.6). Falta un ingeniero. Artículos sorteados: más raros que el uso real.
- Preguntas gastadas: los arreglos se miden con un sorteo nuevo.
