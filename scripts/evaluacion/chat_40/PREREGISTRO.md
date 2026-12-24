# Respuestas completas del chat contra la NSR-10: 40 preguntas nuevas

Escrito y guardado en un commit **antes** de hacer la primera pregunta.

- **Qué se mide:** la respuesta final que lee una persona (`ask_delegado`, el mismo camino de `/consultar`), sin caché. No la búsqueda sola.
- **Preguntas:** artículos sorteados con semilla fija (`sortear.py`) por título; se tomó, en orden de sorteo, el primero que admitía una
  pregunta con respuesta única. Se excluyeron los numerales presentes en los bancos de búsqueda, símbolos y reparto y en el banco base de
  la NSR-10, y C.21.3.5.2, que está en la lista de artículos fijos. Se redactaron leyendo el artículo y sin consultar al chat.
- **Clave:** `elementos` de `preguntas.json`, tomados del PDF oficial (fórmulas leídas en la página, no en el texto extraído).
  I.1.2.1 es la excepción: el texto original dice 3000 m² y la Ley 1796 de 2016 lo cambió a 2000 m².
- **Calificación:**
  - `correcta`: todos los elementos, sin ninguna afirmación normativa falsa que cambie un diseño.
  - `incompleta`: falta algún elemento y nada es falso.
  - `equivocada`: un valor, ecuación o condición de la norma es falso, aunque el resto esté bien.
  - `no_responde`: dice que no lo encontró o falla. Es mejor que una equivocada.
- Aparte se anota si el artículo sorteado llegó a las fuentes y si la cita es correcta.
- **Una corrida por pregunta.** El modelo varía entre corridas: el resultado lleva intervalo de Wilson del 95 % y no distingue
  diferencias pequeñas.
- **Predicción:** entre 24 y 30 correctas; no más de 4 equivocadas.
- **Límites:** un artículo sorteado no es una pregunta frecuente: hay más detalles raros que en el uso real. Califica Claude (Opus 5.6),
  que también escribió la clave y parte del código; falta la revisión de un ingeniero.
- Las 40 quedan gastadas para ajustar en cuanto se lean las respuestas: un arreglo posterior se mide con otro sorteo.
