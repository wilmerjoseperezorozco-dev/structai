# Resultados #352: el buscador no ve la cola de los fragmentos largos

- **Prerregistro:** cuerpo del issue #352 (2026-11-28), enmienda 1 (enrutamiento) y enmienda 2 (colas de al menos 100 caracteres, 2026-12-02). Las dos enmiendas se publicaron antes de calcular cualquier métrica.
- **Código:** `scripts/evaluacion/embeddings_352/`.
- **Resultados por caso:** `data/evaluacion/embeddings_352/`.
- **Todo local:**
  - instantánea del índice del 2026-11-27 (26 808 filas, sha256 `94ced43e…`);
  - la tubería de producción (`ask_delegado`/`ask`: enrutador, búsqueda híbrida y reranker) con la red cortada en el código;
  - sin Supabase, Groq ni OpenAI.
  - Los textos de las normas y los vectores calculados quedan en `_privado`.

## Veredicto

**R1 se cumple en las tres opciones, y la regla elige C** (multilingual-e5-small, 512 tokens). C solo es admisible como **C-búsqueda**: e5 recupera los fragmentos y MiniLM sigue enrutando. C-todo agrega callejones.

Cuesta unos **+0,8 GB de RAM** en la API. Integrarlo es **decisión de Wilmer**: va en otro PR, sin tocar producción y sin borrar el HNSW.

## T: 120 preguntas cuya respuesta está después del carácter 600

| Opción | R@4 (tubería completa) | IC95 Wilson | Solo V acierta / solo X acierta | p McNemar (Holm) | R@4 solo densa* | R@20 solo densa* |
|---|---|---|---|---|---|---|
| V (actual) | **0,233** (28) | [0,17; 0,32] | — | — | 0,175 | 0,375 |
| A (re-troceo) | 0,317 (38) | [0,24; 0,40] | 1 / 11 | 0,0127 | 0,550 | 0,775 |
| B (ventanas) | 0,317 (38) | [0,24; 0,40] | 1 / 11 | 0,0127 | 0,542 | 0,767 |
| **C (e5-small)** | **0,375** (45) | [0,29; 0,46] | 2 / 19 | **0,0007** | **0,792** | **0,917** |

\* Solo la parte vectorial, con el filtro del corpus y motor correctos del fragmento objetivo: aísla el efecto del modelo.

**Las rutas son idénticas en las cuatro opciones** (0 diferencias en T y en N). El enrutador no se tocó.

## N: no regresión (13 casos de motores y 125 de NSR-10, hecho en los 4 primeros)

| Opción | Aciertos | Perdidos frente a V | Ganados | ¿≤ 2 perdidos? |
|---|---|---|---|---|
| V | 126 / 138 | — | — | — |
| A | 127 | 0 | 1 | sí |
| B | 125 | 1 | 0 | sí |
| C | 129 | 1 ("relación ancho plano-espesor w/t", acero formado en frío) | 4 | sí |

## Espacio en Supabase (estimado; tope 450 MB, hoy ~263 MB)

| Opción | Qué agrega | Base estimada |
|---|---|---|
| A | +9 168 filas (13 408 piezas reemplazan 4 240 fragmentos) | ~289 MB |
| B | 16 256 vectores de ventana en una tabla aparte | ~308 MB |
| C | nada: mismo esquema `vector(384)`, se recalculan los vectores | ~263 MB |

## Enmienda 1: ¿e5 también en el enrutador?

Sobre las 96 preguntas del E1, el enrutador contrastivo se recalculó con e5 sobre sus mismos ejemplos (C-todo):

| | Estricto | Aceptable | Callejones falsos |
|---|---|---|---|
| Producción (MiniLM) | 54 | 57 | 12 |
| C-todo (e5) | 54 | 57 | **17** |

- El aceptable empata: 11 preguntas se ganan y 11 se pierden (p = 1).
- Pero C-todo **agrega 5 callejones**, preguntas que terminan en `vulnerabilidad_vivienda`, donde no hay fragmentos. Por eso **no es admisible**.
- Queda **C-búsqueda**. RAM medida en local: 1,19 GB con MiniLM y 2,01 GB con los dos modelos, es decir **+0,82 GB**. Cloud Run tiene hoy 4 GiB.

## Lectura

1. **El truncamiento sí ocultaba la cola.** Solo con vectores, el fragmento objetivo aparece entre los 4 primeros en el 17,5 % de los casos con MiniLM truncado y en el 79 % con e5. La parte léxica y el reranker lo atenuaban poco.
2. **El cuello de botella ahora es el enrutador.**
   - De las 120 preguntas de T, solo 37 llegan al motor correcto: 93 se enrutan por el contrastivo, y muchas preguntas de ensayos de vías caen en geopot.
   - En esas 37, V acierta 18 y C acierta 34.
   - Las demás fallan en todas las opciones, porque la búsqueda se filtra por un motor equivocado. Coincide con los hallazgos de #169 (K6).
3. **A y B son la alternativa sin RAM extra.**
   - Logran +0,083 con el mismo modelo.
   - A no pierde ningún caso en N y suma unos 26 MB a la base.
   - No son la elección prerregistrada (C tiene mayor ΔR@4). Quedan como plan B si los +0,8 GB no caben.

## Desviaciones y errores, declarados

- **Descomposición de preguntas apagada.** En producción la hace un LLM; aquí cada pregunta va tal cual, igual para todas las opciones.
- **Las 2 preguntas de T que van a `apu_precios`** consultan sus propias tablas en Supabase. Sin red no tienen fragmentos, y fallan igual en todas las opciones.
- **Error del banco, corregido antes del análisis.** En la primera corrida de C, el enrutador contrastivo se importó después de reemplazar `embed_query` y quedó atado a e5: 39 rutas cambiaron.
  - Se corrigió (se importa antes y se verifica con una aserción) y se repitió C.
  - Esa corrida (R@4 = 0,325) es, en la práctica, una medición de C-todo en T. Se conserva en `_privado`.
- **El espacio es una estimación** (vector de 1 544 B, tupla de 60 B y HNSW de 1,16 kB por vector, medido); no es una medición en Postgres.
- **Las preguntas de T las escribió Claude** leyendo solo la cola. Pueden compartir palabras con el fragmento; la comparación es relativa.

## Si Wilmer aprueba C-búsqueda (otro PR)

1. Migración probada primero en local:
   - columna nueva `embedding_e5 vector(384)` en lugar de reemplazar, para poder volver atrás;
   - y el índice local reconstruido con e5.
2. `embed_query` para la búsqueda pasa a e5 con el prefijo `query:`. El enrutador sigue llamando a MiniLM.
3. `test_rag_chunk_size_guard.py` se amplía con el límite en tokens de e5 (512).
4. Medir RAM y arranque en frío en Cloud Run antes de cambiar el tráfico. **No se borra el HNSW actual.**
