# Marco metodológico de StructAI: dónde se ubica frente a la frontera actual

**Fecha:** 2026-12-09
**Estado:** documento de posicionamiento, sin resultados nuevos. No toca motores ni datos experimentales.

**Cómo se lee:**
- Cada afirmación sobre StructAI enlaza el archivo o el issue del repositorio que la respalda.
- Las afirmaciones sobre otros sistemas citan su publicación y se limitan a lo que esa publicación dice.
- Donde no hay comparación directa, se dice explícitamente.

---

## 0. Qué es y qué no es StructAI (para no exagerar)

**Qué es.** Un programa de ingeniería civil con tres piezas:
- motores deterministas de cálculo normativo (37 paquetes en `packages/`);
- un ciclo de hipótesis preregistradas;
- un registro central que convierte cada resultado en motor, límite o regla de abstención.

**Cómo se trabaja:**
- Los agentes de IA (Claude Code y Codex) escriben código, corren las pruebas y redactan preregistros.
- Un ingeniero humano, el autor, decide los criterios de ingeniería, autoriza descargas y despliegues, y firma.
- La regla de trabajo está escrita: «Un optimizador propone; el ingeniero firma» ([`docs/IDENTIDAD_RVI.md`](../IDENTIDAD_RVI.md); protocolo permanente en #573).

**Qué no es:**
- **No es un sistema de descubrimiento autónomo.** Ninguna hipótesis se publicó ni pasó a un motor sin decisión humana.
- **No es «IA validada».** «Verificable» significa que cada paso se puede auditar, no que el resultado esté certificado.
- **No hay comparación experimental directa** contra los sistemas citados en la sección 1: StructAI no se ha corrido en sus benchmarks, ni ellos en los nuestros. Lo que sigue compara **diseños y criterios de evidencia**, no desempeño.

---

## 1. StructAI frente a los sistemas de descubrimiento autónomo

### 1.1 El estado del arte que se cita

| Sistema | Qué publica | Dominio y criterio de éxito |
|---|---|---|
| The AI Scientist ([Lu et al., 2024, arXiv:2408.06292](https://arxiv.org/abs/2408.06292)) | Pipeline de extremo a extremo: idea, código, experimento, artículo y revisión automática | Aprendizaje automático. El experimento es código que corre en minutos contra métricas de benchmark. |
| The AI Scientist-v2 ([Yamada et al., 2025, arXiv:2504.08066](https://arxiv.org/abs/2504.08066)) | Búsqueda en árbol con agentes. Un artículo enteramente generado fue aceptado en un taller de ICLR 2025 | Aprendizaje automático. El criterio es la aceptación por revisión de pares de taller. Sakana reporta una publicación posterior en Nature (2026) ([sakana.ai](https://sakana.ai/ai-scientist-nature/)). |
| Evaluación independiente ([Beel, Kan y Baumgart, 2025, arXiv:2502.14297](https://arxiv.org/abs/2502.14297)) | Encuentra limitaciones serias | Hay que dar el pipeline experimental, la ejecución de experimentos es frágil y las afirmaciones públicas casi no se habían verificado de forma independiente. |
| AI co-scientist ([Gottweis et al., 2025, arXiv:2502.18864](https://arxiv.org/abs/2502.18864)) | Multiagente «generar, debatir, evolucionar» | Biomedicina. Algunas hipótesis se validaron en laboratorio (organoides hepáticos). La evaluación por expertos fue pequeña. |

### 1.2 Diferencia de diseño, no de rendimiento

Los sistemas anteriores **optimizan la producción de hallazgos** y los juzgan con benchmarks algorítmicos o con revisión de pares.

StructAI opera en un dominio con tres rasgos que esos criterios no capturan:

1. **La verdad de referencia es física y normativa, no un benchmark.** Un resultado de StructAI se contrasta con:
   - la NSR-10, citando numeral y página: [`docs/AUDITORIA_NSR10_PAGINAS_2026-11.md`](../AUDITORIA_NSR10_PAGINAS_2026-11.md);
   - un ejemplo publicado: el motor de licuación contra la base NGL ([`docs/memoria_calculo/RESULTADOS_330_LICUACION_V2_NGL.md`](../memoria_calculo/RESULTADOS_330_LICUACION_V2_NGL.md), #410, #600);
   - estaciones reales: caudal regional con validación ciega en 257 estaciones ([`scripts/hidro/RESULTADOS_REGIONALIZACION_CAUDALES.md`](../../scripts/hidro/RESULTADOS_REGIONALIZACION_CAUDALES.md), #151).
2. **Los errores tienen consecuencias de seguridad, y eso cambia la función objetivo.** En un benchmark, equivocarse cuesta puntos. En un diseño estructural, un falso «no hay problema» puede ser un riesgo. Por eso StructAI trata la **abstención** como una salida de primera clase y no como un fracaso (sección 3.4):
   - el lenguaje está restringido: ninguna salida declara algo «seguro»;
   - toda salida lleva un aviso de responsabilidad profesional (`packages/contrato-motor`).
3. **El éxito no es publicar, sino graduar o abstenerse.** Una hipótesis solo entra a un motor si cumple los 10 requisitos de [`docs/hipotesis/PROTOCOLO_GRADUACION.md`](../hipotesis/PROTOCOLO_GRADUACION.md):
   - confirmación preregistrada;
   - validación fuera de muestra;
   - superar la línea base simple;
   - contrato tipado;
   - ámbito codificado;
   - paquete de evidencia con hashes y revisión humana (#613).

   Hoy hay 3 paquetes de evidencia: [`caudal_regional@1.0.0`](../evidencia/motor-aquai/caudal_regional@1.0.0.json) (motor-aquai, hidrología, graduado y VIGENTE), [`spt@2.0.0`](../evidencia/motor-licuacion/spt@2.0.0.json) (motor-licuacion, VIGENTE) y [`spt@1.0.0`](../evidencia/motor-licuacion/spt@1.0.0.json) (RETIRADA, reemplazada por la v2). Es decir, **2 motores vigentes** con revisión humana enlazada (#613).

**Lectura sin exageración.** StructAI no «supera» a The AI Scientist. Resuelve otro problema: cómo **impedir** que un hallazgo débil llegue a un cálculo que alguien va a firmar.

La pregunta que el AI Scientist deja abierta, la verificación independiente según Beel et al., es justamente la que el ciclo de StructAI pone en el centro. El precio es la escala: avanzamos a la velocidad de un ingeniero que revisa, no a la de un pipeline.

---

## 2. Agentes en hidrología y simulación física: automatizar frente a delimitar

### 2.1 Literatura reciente

| Trabajo | Qué automatiza |
|---|---|
| AQUAH ([arXiv:2508.02936](https://arxiv.org/abs/2508.02936), 2025) | De una instrucción en lenguaje natural a datos, configuración, simulación hidrológica e informe, en cuencas de EE. UU. |
| HydroAgent ([arXiv:2605.17792](https://arxiv.org/abs/2605.17792), 2026) | Calibración del modelo CREST. Los agentes se acercan al experto humano, pero no lo igualan. |
| HydroMind ([arXiv:2611.23323](https://arxiv.org/abs/2611.23323)) | Agente «comprobable» que guarda el diseño de investigación y cada corrida. |
| Agentes estructurales con OpenSeesPy ([arXiv:2507.02938](https://arxiv.org/abs/2507.02938); [arXiv:2510.05414](https://arxiv.org/abs/2510.05414)) y StructureClaw ([arXiv:2607.14896](https://arxiv.org/abs/2607.14896)) | Generar y verificar modelos de análisis estructural, con benchmarks ejecutables. |

Lo común es que el agente **ejecuta un flujo conocido**: configurar, calibrar, simular, informar. Se mide si lo hace tan bien como un experto.

### 2.2 Lo que StructAI agrega: buscar dónde se rompe el método

En StructAI el agente también automatiza flujos. La diferencia está en que las pruebas preregistradas buscan **el límite de validez** del método: dónde deja de funcionar, a qué escala y por qué.

Ejemplos auditables:

| Hallazgo | Qué se encontró | Evidencia |
|---|---|---|
| Diafragma rígido con muros (HE5b, HE5b2) | El supuesto de diafragma rígido de la práctica corriente equivoca en ≥ 5 % el cortante o la deriva en el 56–96 % de los edificios simulados, según el sistema y la versión de la prueba, sin un dominio seguro. Además se declaró un defecto del propio diseño de la prueba (familia de dominios N ≤ n0). | [`packages/motor-analisis/validacion/RESULTADOS_HE5B2_MUROS_607.md`](../../packages/motor-analisis/validacion/RESULTADOS_HE5B2_MUROS_607.md), #607 |
| Teoría E: un indicador físico a mano (R_piso, rigidez relativa losa–muro) | Decide igual que la norma con el modelo de elementos finitos en plantas regulares: AUC 0,951 [0,942; 0,960] en 864 edificios nuevos. | [`RESULTADOS_TEORIA_E.md`](../../packages/motor-analisis/validacion/RESULTADOS_TEORIA_E.md), #642, #643 |
| Frontera física de la teoría E | Con una sola línea de muros por dirección, la losa como viga es un **mecanismo** y el indicador falla (AUC 0,571). Con dos líneas funciona como filtro (AUC 0,915), pero queda por debajo de la norma. | [`RESULTADOS_TEORIA_E3.md`](../../packages/motor-analisis/validacion/RESULTADOS_TEORIA_E3.md) (#644), [`RESULTADOS_TEORIA_E4.md`](../../packages/motor-analisis/validacion/RESULTADOS_TEORIA_E4.md) (#646) |
| Fallo de escala del DEM | El relieve a 30 m empeora el modelo andino frente al de 90 m: Δ −0,009 [−0,014; −0,003], por el ruido del modelo de superficie. | [`scripts/satelite/RESULTADOS_RESOLUCION_DEM_350.md`](../../scripts/satelite/RESULTADOS_RESOLUCION_DEM_350.md), #350 |
| Fallo de escala espacial | El AUC agrupado (0,827) sobreestima al departamento típico (0,735). La validación aleatoria infla el AUC en 0,06. | [`scripts/satelite/RESULTADOS_GENERALIZACION_DEPARTAMENTOS.md`](../../scripts/satelite/RESULTADOS_GENERALIZACION_DEPARTAMENTOS.md), #349 |
| La escala no importó donde se esperaba | En arroyos del Caribe, la pendiente municipal y la fracción en microcuencas torrenciales mejoran por igual. Eso refutó la predicción fuerte de la teoría A. | [`scripts/satelite/RESULTADOS_PA2_ARROYOS_629.md`](../../scripts/satelite/RESULTADOS_PA2_ARROYOS_629.md), #637 |

**Matiz necesario.** Estos hallazgos son **límites de validez** de métodos conocidos, encontrados en simulaciones y en datos abiertos de Colombia. No son física nueva.

«Descubrir fronteras» significa aquí: localizar con evidencia preregistrada dónde un supuesto de práctica o una variable deja de servir, y codificar ese límite. Los hallazgos los produjo el ciclo humano + agente, no un agente solo.

---

## 3. Preregistro con agentes de IA: de la propuesta a la práctica

### 3.1 La literatura

| Trabajo | Qué propone |
|---|---|
| [Vaccaro (2026), arXiv:2606.11217](https://arxiv.org/abs/2606.11217); versión de posición en ICML 2026 ([PMLR 306](https://proceedings.mlr.press/v306/vaccaro26a.html)) | Extender el preregistro a los experimentos con agentes de IA. Cataloga los «grados de libertad del investigador» propios de ese paradigma y ofrece una plantilla. |
| [Thomas, Gligorić y Shah (2026), arXiv:2606.27687](https://arxiv.org/abs/2606.27687) | Muestra que un LLM puede hacer p-hacking y propone preregistrar contra «el próximo LLM». |

Las dos son **propuestas** para la comunidad de investigación con agentes.

### 3.2 Cómo lo aplica StructAI (con evidencia)

| Práctica | Cómo se implementa | Evidencia |
|---|---|---|
| Preregistro con hash antes de ver los datos | El archivo de preregistro se publica en un commit y se comenta en el issue con su SHA-256 **antes** de generar o cruzar datos. El código del análisis queda congelado en ese commit. | Teoría E: comentarios en #642 (E3: 7553219857; E4: 7553732256). P-A2: comentario 7540331969 en #629. #603: comentario 7529936360. A-v2: [`scripts/satelite/PRERREGISTRO_AV2_SATURACION.md`](https://github.com/wilmerjoseperezorozco-dev/structai/blob/0e0e804/scripts/satelite/PRERREGISTRO_AV2_SATURACION.md) (commit 0e0e804, rama `research/teoria-a-v2`) |
| Criterios que no se mueven | Los umbrales de E3 y E4 son los mismos de E1 y E2. Lo que se reporta por subgrupos está marcado como descriptivo y no cambia el veredicto. | [`PRERREGISTRO_TEORIA_E3.md`](../../packages/motor-analisis/validacion/PRERREGISTRO_TEORIA_E3.md), [`PRERREGISTRO_TEORIA_E4.md`](../../packages/motor-analisis/validacion/PRERREGISTRO_TEORIA_E4.md) |
| Fe de erratas pública | Se encontró un error del agente en la función que ubicaba los muros. El veredicto preregistrado no se cambió y la corrección se publicó como análisis exploratorio. | Sección «Fe de erratas» de [`RESULTADOS_TEORIA_E.md`](../../packages/motor-analisis/validacion/RESULTADOS_TEORIA_E.md) |
| Corrección del diseño antes de los datos reales | La prueba de saturación de A-v2 daba falsas refutaciones en simulación (6/20). Se corrigió **antes** de tocar datos reales y se documentó en el preregistro. | [`PRERREGISTRO_AV2_SATURACION.md`](https://github.com/wilmerjoseperezorozco-dev/structai/blob/0e0e804/scripts/satelite/PRERREGISTRO_AV2_SATURACION.md) (commit 0e0e804, rama `research/teoria-a-v2`), sección «Simulación previa» |
| Archivo honesto de teorías refutadas | La teoría A se evaluó con dos predicciones: P-A1 se cumplió y P-A2 falló. Se archivó **sin reformularla a posteriori**. A-v2 se abre como enmienda nueva, con datos no vistos y con el held-out del Caribe cerrado. | [`docs/investigacion/TEORIAS_CANDIDATAS.md`](TEORIAS_CANDIDATAS.md), #631, #637, #638 |
| Negativos publicados | De las 93 hipótesis del registro: 25 NO_CONFIRMADA, 7 EN_CONTRA, 3 NO_CONCLUYENTE y 1 NO_EVALUABLE. | [`docs/hipotesis/registro_hipotesis.json`](../hipotesis/registro_hipotesis.json), [`REGISTRO_HIPOTESIS.md`](../hipotesis/REGISTRO_HIPOTESIS.md) |
| Validación estructural en el CI | El CI falla si un `RESULTADOS_*.md` no está en el registro. Los archivos derivados se regeneran y se verifican (`--verificar`). | [`scripts/inventario/registro_hipotesis.py`](../../scripts/inventario/registro_hipotesis.py), [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) |

### 3.3 Grados de libertad que siguen abiertos (en el sentido de Vaccaro)

- **El mismo agente propone la hipótesis, escribe el preregistro y corre la prueba.** El humano revisa, pero no hay un segundo equipo independiente.
- **Los comentarios de GitHub se pueden editar.** El ancla fuerte es el hash del commit en un repositorio público, no el comentario. No usamos un registro externo con sello de tiempo, como OSF o AsPredicted.
- **El reajuste de un umbral con datos ya vistos** (R* de 0,010704 a 0,008451 tras la fe de erratas) se hizo antes de los edificios nuevos y está declarado, pero es una decisión del investigador.
- **No aplicamos el protocolo de «preregistrar contra el próximo LLM»** de Thomas et al.

### 3.4 Lo que creemos propio: de un fallo a una regla formal de abstención

Cada hipótesis que falló o que solo vale en un ámbito puede llevar una regla (`regla.cuando`, `regla.mensaje`) que se publica en [`packages/contrato-motor/contrato_motor/reglas_abstencion.json`](../../packages/contrato-motor/contrato_motor/reglas_abstencion.json).

- Los motores la consultan con `reglas_aplicables(contexto)` ([`abstencion.py`](../../packages/contrato-motor/contrato_motor/abstencion.py)).
- El número de reglas y su acción (ABSTENERSE, ADVERTIR o NO_PREDECIR) se leen en ese archivo, que se genera del registro.

**Ejemplo reciente:**
1. E3 falló en plantas irregulares.
2. La regla `AB-RVI-TEORIA-E3-642` hace que el indicador R_piso **no responda** si el ingeniero declara cualquier irregularidad en planta de la Tabla A.3-6 y lo remita al modelo semirrígido ([`packages/motor-analisis/src/diafragma_r_piso.py`](../../packages/motor-analisis/src/diafragma_r_piso.py), #645).
3. E4 no logró levantar esa abstención (#646).

No encontramos en la literatura citada un mecanismo equivalente que convierta resultados negativos preregistrados en restricciones ejecutables de un sistema en uso. Esta afirmación tiene un límite: la búsqueda fue acotada y no es una revisión sistemática.

---

## 4. Mapa multidisciplinario del programa

| Disciplina | Qué se atacó | Evidencia principal |
|---|---|---|
| Ingeniería civil: estructuras | Análisis 3D con diafragma, derivas, FHE, columnas multimaterial, punzonamiento, cargas, nudos | #274, #444, #490, #574, `packages/motor-analisis`, `packages/motor-columnas` |
| Ingeniería civil: geotecnia | Licuación medida contra NGL, pilotes, contención por etapas, taludes (estacionado) | #328–#330, #410, #600, #118, #547, #241 |
| Ingeniería civil: hidráulica e hidrología | Caudal regional graduado, AquAI (Res. 0330), crecientes torrenciales | #151, #629, `packages/motor-aquai` |
| Ingeniería civil: costos y obra | APU, mano de obra medida, brecha norma–práctica | #528, #540, #519 |
| Ciencias de la computación | Motores deterministas con contrato tipado (`extra="forbid"`), RAG normativo, embeddings | `packages/contrato-motor`, #352 |
| Inteligencia artificial | Arquitectura de razonamiento verificable (RVI): el LLM orquesta y los motores calculan; agentes de desarrollo bajo protocolo | #578, [`docs/IDENTIDAD_RVI.md`](../IDENTIDAD_RVI.md), #573 |
| Estadística experimental | Preregistro, held-out temporal y espacial, bootstrap por grupo, Holm, no inferioridad, equivalencia | [`scripts/satelite/PROTOCOLO_ANALISIS.md`](../../scripts/satelite/PROTOCOLO_ANALISIS.md), #349, #603, #642 |
| Geomática y teledetección | DEM Copernicus 30/90 m, CHIRPS, delineación de microcuencas (D8), Sentinel-1 | #350, #629, `scripts/satelite/` |
| Gestión del riesgo de desastres | UNGRD 2019–2024, susceptibilidad municipal, sesgo de reporte, amenaza hídrica frente a sísmica | `scripts/satelite/RESULTADOS_SESGO_REPORTE.md`, `RESULTADOS_H5_ASIMETRIA.md`, #273 |
| Ingeniería de software crítico | CI con inventarios regenerados y verificados, pruebas literales a mano, paquetes de evidencia, compuerta de publicación | `.github/workflows/ci.yml`, `docs/evidencia/`, #613, [`docs/PROTOCOLO_CALIDAD.md`](../PROTOCOLO_CALIDAD.md) |
| Epistemología y metaciencia | Teorías candidatas con predicciones falsables, archivo de refutaciones, explicaciones rivales, auditoría de novedad | [`TEORIAS_CANDIDATAS.md`](TEORIAS_CANDIDATAS.md), #631, #642 |

---

## 5. Limitaciones actuales (sin atenuantes)

1. **Sin revisión de pares externa.** Ningún resultado de StructAI ha pasado por una revista o un congreso. Hay un solo investigador principal, sin revisión externa por pares.
2. **Simulación, no edificios reales.** La teoría E se validó en edificios simulados con nuestro propio modelo de elementos finitos (3 vanos en X, lineal, sin torsión accidental). Falta un ejemplo publicado independiente; por eso el indicador está como CANDIDATA.
3. **Pocos motores graduados por completo.** Solo 3 paquetes de evidencia y 2 motores vigentes (caudal regional y licuación v2). Muchos motores están «con endpoint, despliegue sin verificar».
4. **Producción detenida.** La API en Cloud Run está apagada por facturación. Hay un aviso de mantenimiento (#641). Nada de lo descrito está en uso por terceros hoy.
5. **Datos con sesgo.** Los registros de la UNGRD tienen sesgo de reporte documentado. La mayoría de las pruebas son de Colombia y varias solo del Caribe. La generalización fuera del país no está probada.
6. **Independencia limitada.** El mismo ciclo humano + agente propone, prueba y juzga. Faltan replicación por terceros y un registro externo con sello de tiempo.
7. **Errores del propio agente.** Ya hubo al menos un error de implementación que se descubrió tarde (apoyos corridos un vano en E1). Se corrigió con fe de erratas, pero muestra que la verificación por pruebas literales no atrapa todo.
8. **Comparación con la literatura.** No hemos corrido StructAI en los benchmarks de los sistemas citados ni a la inversa. La búsqueda bibliográfica de este documento fue acotada, no sistemática. Algunas referencias de 2026 se leyeron solo por su resumen o su página de anuncio. El experimento controlado que mediría el efecto causal del protocolo frente a un agente sin restricciones está diseñado en #648 y todavía no se ha corrido.
9. **Material normativo con licencia.** El texto de la NSR-10, las NTC, el ACI y el AISC no se versiona. Se citan numeral y página, lo que limita la reproducibilidad externa sin acceso a esas normas.

---

## Referencias externas

- Lu, C. et al. (2024). *The AI Scientist: Towards Fully Automated Open-Ended Scientific Discovery.* [arXiv:2408.06292](https://arxiv.org/abs/2408.06292)
- Yamada, Y. et al. (2025). *The AI Scientist-v2: Workshop-Level Automated Scientific Discovery via Agentic Tree Search.* [arXiv:2504.08066](https://arxiv.org/abs/2504.08066)
- Sakana AI (2026). Anuncio de la publicación en Nature. [sakana.ai/ai-scientist-nature](https://sakana.ai/ai-scientist-nature/)
- Beel, J., Kan, M.-Y. y Baumgart, M. (2025). *Evaluating Sakana's AI Scientist.* SIGIR Forum. [arXiv:2502.14297](https://arxiv.org/abs/2502.14297)
- Gottweis, J. et al. (2025). *Towards an AI co-scientist.* [arXiv:2502.18864](https://arxiv.org/abs/2502.18864)
- AQUAH (2025). [arXiv:2508.02936](https://arxiv.org/abs/2508.02936) · HydroAgent (2026). [arXiv:2605.17792](https://arxiv.org/abs/2605.17792) · HydroMind. [arXiv:2611.23323](https://arxiv.org/abs/2611.23323)
- Agentes de análisis estructural: [arXiv:2507.02938](https://arxiv.org/abs/2507.02938), [arXiv:2510.05414](https://arxiv.org/abs/2510.05414); StructureClaw [arXiv:2607.14896](https://arxiv.org/abs/2607.14896)
- Vaccaro, M. (2026). *Preregistration for Experiments with AI Agents.* [arXiv:2606.11217](https://arxiv.org/abs/2606.11217); ICML 2026, [PMLR 306](https://proceedings.mlr.press/v306/vaccaro26a.html)
- Thomas, Gligorić y Shah (2026). *Mitigating LLM-based p-Hacking by Preregistering for the Next LLM.* [arXiv:2606.27687](https://arxiv.org/abs/2606.27687)
