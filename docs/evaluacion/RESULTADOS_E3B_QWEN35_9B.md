# Resultados E3b: qwen3.5:9b frente a qwen2.5:7b (#302), 2026-12-28

Preregistro y enmiendas: [PREREGISTRO_E3B_QWEN35_9B.md](PREREGISTRO_E3B_QWEN35_9B.md). Análisis:
`scripts/evaluacion/e3b_comparar.py`. Totales: `scripts/evaluacion/e3b_resultados.json`.

## Resultado

**No se detecta diferencia.** qwen2.5:7b aprueba 138 de 142 pruebas y qwen3.5:9b, 136 de 142. Según la regla fijada, no se afirma
que sean equivalentes y qwen3.5:9b no pasa a ser el modelo del CI nocturno ni el alumno de E4.

| | qwen2.5:7b | qwen3.5:9b |
|---|---|---|
| Aprobadas (hasta un reintento) | 138 = 97,2 % [93,0; 98,9] | 136 = 95,8 % [91,1; 98,0] |
| Primer intento (descriptivo) | 137 | 136 |
| NSR-10 (125) | 121 | 120 |
| Motores (13) | 13 | 12 |
| Resto (4) | 4 | 4 |
| Tiempo por llamada, p50 / p95 (descriptivo) | 78 s / 185 s | 99 s / 255 s |

- Diferencia apareada (qwen3.5 − qwen2.5): −1,4 puntos, IC95 [−4,2; +1,4].
- McNemar exacto: 1 caso solo de qwen3.5 y 3 solo de qwen2.5, p = 0,625.
- Sin fallos de infraestructura. Ninguna respuesta vacía ni cortada. La entrada más larga fue de 8.589 tokens, lejos de los 16.384.

## Lo que esta batería no puede ver

La línea base ya aprueba el 97,2 %. **Un modelo perfecto solo podría ganarle 2,8 puntos, y el efecto mínimo detectable es de 3,9.** Con
estas 142 pruebas es muy difícil demostrar que otro modelo sea mejor; sí se vería uno claramente peor. Antes de comparar más
modelos hace falta una batería más difícil.

**Corrección del 2026-12-29** (auditoría de Codex). La primera versión decía que era imposible demostrar una mejora. No es exacto: con
142 de 142, el IC por bootstrap daría [+0,7; +5,6] puntos y la regla fijada diría «mejora», mientras que McNemar exacto daría p = 0,125.
Las dos reglas se contradicen cuando hay tan pocos casos distintos. El resultado de este experimento no cambia: el IC cruza cero y
p = 0,625. Un preregistro nuevo debe decir cuál de las dos manda.

## Lectura de los siete casos con algún fallo (posterior, no cambia el resultado)

- **Dos fallos de qwen3.5 son respuestas correctas que el calificador rechaza** por formato: los tres tipos de conexión excéntrica
  con negrita (`**Ángulos** conectados`) y el coeficiente de uniformidad escrito en LaTeX (`D_{60}`).
- **Un aprobado de qwen2.5 contiene un error:** da bien la fórmula de Cu, pero dice que un Cu alto indica gradación uniforme. Es al revés.
  La búsqueda de palabras no lo nota.
- **qwen3.5 se abstuvo con la respuesta delante** en pandeo lateral de vigas de aluminio: dijo que el Título F solo cubre acero.
- **qwen2.5 contestó otra cosa** en pernos: dio el espaciamiento máximo cuando se preguntaba el mínimo.
- **Los dos dicen que el f'c mínimo general es 21 MPa.** Es 17 MPa (C.1.1.1); 21 MPa es de C.21.1.4.2, para elementos con requisitos
  sísmicos. El texto de C.1.1.1 está en el índice, pero la búsqueda no lo entregó. El fallo es de recuperación y no del modelo.
- Los otros dos casos que fallan ambos son el nivel de protección del aluminio en agua salada y la probabilidad de rotura del vidrio.

## Referencia frente al maestro (descriptiva, no decide)

En las 125 preguntas comunes con la fase 2, modo índice local: qwen3.5:9b aprueba 120, qwen2.5:7b, 121, y
`openai/gpt-oss-120b` aprobó 114. No es una comparación justa: el maestro respondió con el código de noviembre y sin reintento.
No indica que un modelo local sea mejor que el maestro.

## Condiciones

- Commit `dfa0e949`, índice `844804d641ca…`, Ollama 0.40.25 al empezar y al terminar los dos brazos, qwen3.5 sin razonamiento.
- Una corrida por modelo. El equipo estaba en uso, así que los tiempos no son una medida de velocidad.
- Los registros con preguntas, contexto y respuestas quedan en local porque citan texto de la norma. SHA-256: línea base `8808fe9b2f15…`,
  candidato `693f9ff448fd…`.
