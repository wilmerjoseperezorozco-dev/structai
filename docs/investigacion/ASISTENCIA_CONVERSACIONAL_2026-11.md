# Asistencia conversacional con andamiaje para StructAI

**Investigación y diseño, 28 de noviembre de 2026.** Este documento propone cómo hacer que el chat de StructAI recuerde la conversación, entienda la intención del ingeniero aunque la pregunta no sea perfecta, le sugiera el siguiente paso técnico, reconozca lo que no sabe y trabaje con fotos, documentos y audio. También dice qué cuesta cada cosa y qué riesgos trae. No cambia nada en producción: cada fase se mide antes de integrarse (`docs/PROTOCOLO_CALIDAD.md`).

## 0. Expectativa honesta

La meta no es "superar a los humanos más inteligentes". Es que un ingeniero civil llegue **más rápido y con menos errores** a una decisión que sigue siendo suya. StructAI **orienta y no autoriza**: la firma y la responsabilidad son del profesional (Ley 400 de 1997). Las afirmaciones de calidad se miden con un protocolo preregistrado, igual que los motores. Lo que no se mide no se anuncia.

## 1. Lo que hay hoy

| Capacidad | Estado actual | Evidencia en el código |
|---|---|---|
| Memoria de la conversación | **No existe.** Cada pregunta viaja sola: `AskRequest` y `ConsultarRequest` solo tienen `pregunta`. La web guarda el historial en `localStorage`, pero solo para mostrarlo. Una pregunta como «¿y en Cali?» llega sin el tema anterior. | `apps/api/main.py` (`AskRequest`), `apps/web/src/components/Chat.tsx` (`HISTORY_KEY`) |
| Intención | Hay un enrutador por palabras clave y otro semántico, y la descomposición de preguntas compuestas. La intención se infiere de **una sola** pregunta. | `rag_multi_norma.route_query`, `_descomponer_pregunta`, benchmark #169 |
| Sugerencias | Fijas, y **solo al inicio** (`messages.length <= 1`). Ninguna sugerencia después de una respuesta. | `Chat.tsx`, `GRUPOS_SUGERENCIAS` |
| Transparencia | Buena base: aviso de responsabilidad determinista, detector de alucinación numérica, avisos de vigencia y «No encontré eso en las normas que tengo cargadas». **Falta medirla.** No hay una tasa de abstención correcta ni de sobre-rechazo, y la cobertura del corpus no se le muestra al usuario. | `_detectar_posible_alucinacion_numerica`, `aviso_vigencia`, `AVISO_RESPONSABILIDAD_PROFESIONAL` |
| Multimodal | **No existe en el chat.** `/detect` (visión YOLO/RF-DETR) está apagado. No se aceptan PDF ni audio, y no se generan gráficos ni documentos desde el chat. | `ENABLE_YOLO=false`, #222 |
| Grafo de procesos | Existe y es verificable: 28 nodos que declaran qué magnitud consume y produce cada motor, con evidencia en el código. Solo **1 cadena** está probada de punta a punta. | `docs/coherencia_motores.json`, `scripts/inventario/cadenas_ejecucion.py` |

## 2. Las seis piezas

### A. Memoria y comprensión del contexto

**Cómo se hace en la práctica.** El enfoque dominante en RAG conversacional es **reescribir la última pregunta como una pregunta autónoma** usando los turnos anteriores, y recuperar con esa reescritura. Así lo hace el benchmark MTRAG y la mayoría de los sistemas de la tarea SemEval-2026 Task 8 ([MTRAG](https://arxiv.org/pdf/2501.03468), [arXiv 2603.10524](https://arxiv.org/html/2603.10524)). La consigna habitual es reescribir lo mínimo, no inventar y devolver la pregunta tal cual si ya es autónoma.

Hay dos lecciones de esos trabajos:

1. **La reescritura pierde restricciones dichas antes.** Concatenar la pregunta original con su reescritura funcionó mejor que cualquiera de las dos sola ([Sifei, SemEval-2026](https://arxiv.org/pdf/2606.28352)).
2. **Los errores se acumulan turno a turno.** Estrategias más complejas, como la expansión en muchas consultas, empeoraron los resultados en algunos equipos. Son preprints de una tarea compartida, así que esto se toma como hipótesis para medir, no como hecho.

**Diseño para StructAI.**

1. **La web manda los últimos N turnos.** El servidor sigue sin estado, que es más simple y no guarda conversaciones nuevas en Supabase, que está cerca del límite del plan gratuito.
2. **Reescritura con regla primero.** Solo se reescribe si la pregunta es elíptica (pronombres, «¿y en…?», «¿y si…?», ninguna norma ni magnitud explícita). Así no se gasta una llamada al LLM en cada turno. La reescritura usa un modelo pequeño y barato.
3. **«Entendí: …» visible.** La respuesta muestra la pregunta reescrita. Si el sistema entendió mal, el ingeniero lo ve y lo corrige. Esto es transparencia y control de intención al mismo tiempo.
4. **Ficha del caso.** Más útil que el historial crudo es un estado estructurado y editable: municipio, uso y grupo de uso, número de pisos, sistema estructural, tipo de suelo, datos de ensayo. Se extrae de la conversación, se muestra al ingeniero y él la corrige. Los motores la usan como entrada, sin volver a preguntar.

**Lo que acarrea.**
- **Caché.** Hoy la llave es la pregunta normalizada. Dos «¿y en Cali?» con temas distintos devolverían la misma respuesta. La llave tiene que ser la pregunta **reescrita**.
- **Costo.** Una llamada más por turno elíptico, del presupuesto diario de Groq (200.000 tokens). El historial también alarga el prompt.
- **Privacidad.** El historial viaja al proveedor del LLM. Se envía solo lo necesario (N turnos, sin datos personales) y se declara en la política de privacidad (Ley 1581 de 2012).
- **Latencia.** La reescritura agrega una llamada antes de la recuperación.

### B. Intención real y preguntas de aclaración

**Cómo se hace.** Hay dos tipos de pregunta del asistente. Las **aclaratorias** resuelven una ambigüedad de lo ya dicho. Las **proactivas** piden un dato que falta y cambia el resultado ([arXiv 2507.21389](https://arxiv.org/html/2507.21389v1), [arXiv 2410.15297](https://www.arxiv.org/pdf/2410.15297)). Los modelos sin ajuste tienden a hacer preguntas genéricas que no avanzan la conversación. Un estudio con usuarios encontró que aclarar evita correcciones posteriores, pero también puede bajar la atención del usuario sobre los problemas que quedan ([arXiv 2611.01087](https://arxiv.org/pdf/2611.01087)).

**Diseño para StructAI.** Es la regla R2 del protocolo (nunca adivinar) llevada a la conversación:
- **Cuándo preguntar.** Solo si el dato que falta **cambia la respuesta** y la norma lo pide: el municipio para Aa y Av, el grupo de uso para el coeficiente de importancia, el tipo de suelo para el espectro. Lo dicen los esquemas de los motores: un campo obligatorio sin valor es una aclaración necesaria. Así la decisión no depende de lo que el LLM crea.
- **Cómo preguntar.** Una sola pregunta por turno, con opciones en botones cuando el dominio es cerrado (grupos de uso I–IV, perfiles de suelo A–F).
- **Qué no hacer.** No preguntar lo que no cambia el resultado, ni bloquear una respuesta general que sí se puede dar. Se responde lo que se sabe y se pide el dato para lo demás.

### C. Andamiaje: el próximo paso claro

**Cómo se hace.** En la literatura, una respuesta proactiva es la respuesta más un elemento extra: una pregunta de seguimiento o información adicional ([arXiv 2410.15297](https://www.arxiv.org/pdf/2410.15297)). Los trabajos recientes separan **encontrar el vacío de conocimiento** de **redactar la respuesta** ([arXiv 2601.09926](https://arxiv.org/pdf/2601.09926v2)), y coinciden en que la utilidad de una sugerencia es difícil de medir.

**Diseño para StructAI: andamiaje desde el grafo, no inventado por el LLM.** La ventaja de StructAI es que ya sabe qué produce y qué consume cada motor (`coherencia_motores.json`). El siguiente paso se calcula así:

1. Se toman las magnitudes que la conversación ya tiene: lo que produjo el último motor y lo que está en la ficha del caso.
2. Se buscan los motores cuya entrada usa esas magnitudes. Ejemplo: después de la zona sísmica, el espectro y la fuerza horizontal equivalente; después de la exploración geotécnica, la capacidad portante y la licuación si hay arenas bajo el nivel freático.
3. Para cada uno se dice qué datos faltan.
4. El LLM solo **redacta** dos o tres sugerencias con esos insumos. Cada sugerencia, al pulsarla, abre el formulario del motor con lo que ya se sabe, o hace la pregunta siguiente.

**Por qué así.**
- **Nunca sugiere algo que no existe.** Es la regla «lo anunciado debe existir». Si el grafo no tiene el motor, la sugerencia dice que StructAI no lo calcula, como con el estructural apagado.
- **Es medible.** Una sugerencia es válida o no según el grafo.
- **Sigue la secuencia real del diseño.** Va de sísmica a geotecnia, de geotecnia a cimentación, de cimentación a presupuesto, que es como un ingeniero completa un proyecto.

**Lo que acarrea.** Hay que completar el grafo: 1 de N cadenas probada no basta para recomendar con confianza. Cada recomendación de encadenar dos motores debe apoyarse en una cadena probada o decir que no lo está.

### D. Manifiesto de transparencia y reconocer los límites

**Lo que dice la investigación.** Recuperar documentos no resuelve por sí solo la abstención. Los sistemas RAG **rechazan de más**, incluso lo que podrían responder ([arXiv 2509.01476](https://arxiv.org/html/2509.01476v3)). Con contexto engañoso, modelos de 3,8B a 8B parámetros todavía respondieron el 41,6 % de las preguntas aunque se les pidió abstenerse ([GRAB-RAG, AACL 2026](https://aclanthology.org/2026.aacl-long.153.pdf)). Hay un intercambio inevitable entre responder más y rechazar mejor ([UAEval4RAG](https://arxiv.org/html/2412.12300v1)), y entrenar para razonar empeora la abstención ([AbstentionBench](https://arxiv.org/html/2506.09038)). Por eso hay que medir **las dos tasas**.

**Diseño para StructAI.**
1. **Respuesta en tres estados, visibles en la interfaz.**
   - *Respaldada:* cada cifra viene de una fuente citada o de un motor.
   - *Parcial:* se dice qué parte no tiene respaldo.
   - *No lo tengo:* se dice qué norma o dato falta y dónde buscarlo.
2. **Cobertura declarada.** Una página «Qué sabe StructAI» generada del corpus real: normas, títulos y vigencia. El chat la enlaza cuando se abstiene.
3. **Cifras solo de fuente.** El detector de alucinación numérica deja de ser solo una advertencia. Una cifra sin respaldo se marca en la respuesta o se retira.
4. **Medición.** Un conjunto de preguntas **sin respuesta en el corpus**, escritas a mano con las categorías de UAEval4RAG. Se mide la abstención correcta y el sobre-rechazo, con criterio preregistrado.

### E. Multimodal

| Modalidad | Para qué le sirve al ingeniero | Cómo se haría | Límites y riesgos |
|---|---|---|---|
| **Foto** (fisuras, humedad, armado, planos) | Describir lo visible y orientar qué inspeccionar o ensayar | Modelo de visión por API. Groq ofrece Llama 4 Scout con entrada de imagen ([docs de visión](https://console.groq.com/docs/vision)); verificar el modelo vigente y su costo por imagen antes de usarlo | **Describir no es diagnosticar.** Una patología estructural no se dictamina por foto. Las fotos pueden tener personas o placas (Ley 1581). Se procesan sin guardarse. |
| **PDF** (estudio de suelos, memoria, pliego) | Extraer los datos de ensayo a la ficha del caso; preguntar sobre el documento | Extracción local de texto con una librería de licencia permisiva (**no PyMuPDF**, que es AGPL y está vetada) y luego el RAG sobre el documento | Memorias reales solo con autorización escrita, anonimizadas y nunca en el repositorio. No se guardan en Supabase (espacio limitado). |
| **Audio** (dictar en obra) | Preguntar con las manos ocupadas | Transcripción con Whisper ([Groq ofrece whisper-large-v3](https://docs.litellm.ai/docs/providers/groq)) y la transcripción visible antes de enviar | La voz es dato personal: se transcribe y se descarta. |
| **Gráficos** (espectro, diagramas de momento, curvas) | Ver el resultado de un motor | Generados **de forma determinista** desde la salida del motor (SVG), no por un modelo generativo | Ninguno nuevo: es la misma salida del motor, dibujada. |
| **Documentos** (memoria de cálculo, informe) | Entregar el cálculo con trazabilidad | Plantilla desde el `ResultadoMotor` de cada paso: ecuación, norma, supuestos, aviso | Lleva el aviso de responsabilidad; el ingeniero la revisa y la firma. |
| **Código** (script Python, hoja de cálculo) | Reproducir el cálculo por su cuenta | Generar el llamado a la API o la hoja con las fórmulas del motor | Debe reproducir el mismo número que el motor; se prueba igual que `examples/`. |
| **Imágenes generadas** (renders, "cómo se vería") | Poco valor técnico | No se propone | Una imagen inventada de un detalle constructivo puede inducir a error. |

### F. Evaluación y seguridad

Nada de esto se integra sin medición. El patrón es el mismo del benchmark del enrutador (#169) y del held-out K6:

1. **Conversaciones multi-turno escritas a mano**, por el responsable o por colegas, sin mirar el sistema. Con elipsis, cambios de tema, datos que faltan y preguntas sin respuesta en el corpus.
2. **Métricas por pieza:**
   - reescritura correcta;
   - recuperación con y sin historial;
   - aclaración necesaria contra innecesaria;
   - sugerencias válidas según el grafo y aceptadas por el usuario;
   - abstención correcta, sobre-rechazo y cifras sin respaldo.
3. **Criterio fijado antes de ver resultados.** Se integra si mejora con un IC que no cruza cero y no empeora las baterías `test_rag_*_regresion.py`.

## 3. Fases propuestas

| Fase | Qué | Depende de | Criterio para integrar (a preregistrar) |
|---|---|---|---|
| **F0** | Línea base: 40 conversaciones multi-turno escritas a mano y 30 preguntas sin respuesta en el corpus; medir el sistema actual | El responsable escribe las conversaciones | — (solo mide) |
| **F1** | Memoria: N turnos desde la web, reescritura solo si la pregunta es elíptica, «Entendí: …», llave de caché con la pregunta reescrita | F0 | Recuperación en turnos elípticos mejora sin bajar en los autónomos |
| **F2** | Próximo paso desde el grafo de motores, con 2 o 3 sugerencias tras cada respuesta que abren el formulario | F1, completar cadenas probadas | ≥ 95 % de sugerencias válidas según el grafo; tasa de aceptación medida |
| **F3** | Aclaración por campo obligatorio faltante y respuesta en tres estados; página de cobertura | F0 | Abstención correcta sube sin que el sobre-rechazo suba más de lo preregistrado |
| **F4** | Ficha del caso editable y extracción de PDF | F1, F3 | Extracción de campos medida contra estudios sintéticos o anonimizados |
| **F5** | Fotos (descripción con límites), dictado por voz, gráficos y memoria desde los motores | F3, F4 | Por modalidad; las fotos nunca emiten dictamen |

## 4. Decisiones que le tocan al responsable

1. **Proveedor y costo.** La memoria y el multimodal aumentan el uso de Groq. Hay que decidir si se sigue en el plan gratuito con límites por usuario, o se paga.
2. **Privacidad.** Qué se envía al proveedor del LLM, y cómo se actualiza la política de privacidad para fotos, audio y documentos.
3. **Quién escribe las conversaciones de F0**, sin ver el sistema (como el held-out K6).
4. **Orden.** Se recomienda F0 → F1 → F3 → F2. La memoria y la honestidad van antes que la proactividad: sugerir con un contexto mal entendido es peor que no sugerir.

## Fuentes

- MTRAG, benchmark multi-turno para RAG: https://arxiv.org/pdf/2501.03468
- Reescritura y estabilidad en RAG multi-turno (SemEval-2026 Task 8): https://arxiv.org/html/2603.10524 · https://arxiv.org/pdf/2606.28352 · https://arxiv.org/pdf/2605.00631
- ChatQA: https://arxiv.org/pdf/2401.10225
- Respuestas proactivas y preguntas de seguimiento: https://www.arxiv.org/pdf/2410.15297 · https://arxiv.org/html/2507.21389v1 · https://arxiv.org/pdf/2601.09926v2
- Impacto de las preguntas aclaratorias: https://arxiv.org/pdf/2611.01087
- Abstención y calibración en RAG: https://arxiv.org/html/2509.01476v3 · https://arxiv.org/html/2412.12300v1 · https://arxiv.org/html/2506.09038 · https://aclanthology.org/2026.aacl-long.153.pdf · https://arxiv.org/pdf/2610.28340
- Visión y voz en Groq: https://console.groq.com/docs/vision · https://docs.litellm.ai/docs/providers/groq

La mayoría son preprints. Sus hallazgos se tratan como hipótesis que StructAI mide con sus propios datos, no como resultados establecidos.
