# Teorías candidatas de StructAI

Una teoría candidata es un **mecanismo** que explica varios hallazgos independientes, hace **predicciones nuevas** (no usadas para construirla) y puede fallar. Este documento no da nada por demostrado. Cada predicción se preregistra antes de mirar los datos y se publica aunque falle. "Verificable" no es "validado".

| Id | Teoría candidata | Estado |
|---|---|---|
| **A** | Una variable dominante gana al índice compuesto cuando lo agregado es poco confiable, poco representativo o se estima con pocos datos | **Archivada (2026-12-09):** P-A1 se cumple (#603), P-A2 falla (#637). Sin aporte original demostrado; se archiva sin reformular, por decisión de Wilmer |
| B | La práctica se aparta de la norma donde el detalle es caro y poco visible (#519, #460, #528, #524) | Pendiente |
| C | El inventario oficial registra amenaza × capacidad de reporte (#629 A3, sesgo de reporte) | Pendiente |
| D | Convertir refutaciones en reglas de abstención reduce los errores graves (#412, épica #601) | Pendiente |
| E | Rigidez relativa losa–muro como parámetro dominante del error del diafragma (HE5, HE5b y HE5b2) | **Corroborada en forma débil (2026-12-09, #642):** AUC 0,951 en edificios nuevos, no inferior a la norma con el modelo semirrígido; la forma "parámetro único" falló en la muestra. **E3 (plantas irregulares) NO PASA** (AUC 0,571; falla con muros asimétricos). **E4** (irregulares con dos líneas de muros): AUC 0,915 pero inferior a la norma con semirrígido, solo filtro. Indicador en motor-analisis solo para plantas regulares (#645) |
| F | Un sensor audita si su ventana cubre el evento; alerta solo si resolución + latencia < Tc (#629) | Pendiente |

---

## Programas de investigación (cuatro pilares)

Las teorías se organizan en cuatro programas. **Hasta que se evalúen P-A1 y P-A2, el trabajo activo es solo el pilar A.** Los demás quedan como agenda, sin preregistros nuevos.

| Pilar | Teoría | Issues donde vive la evidencia | Predicción falsable prevista | Antecedente propio que hay que explicar |
|---|---|---|---|---|
| **A. Datos territoriales** | Parsimonia condicionada por la confiabilidad | #601 (rescates), #603 (P-A1), #629 A2 (P-A2), #616 (dato de lote), #595 | P-A1 y P-A2 (abajo) | `DVT-SUSC-MUN` (compuesto con AUC 0,90) |
| **B. Ingeniería de obra** | La práctica se aparta de la norma donde el detalle cuesta mucha mano de obra y queda oculto tras el vaciado | #519 (brecha norma–práctica), #528 (mano de obra), #524 (concreto), #460 (barras y traslapos), #531 (enmiendas), #522 (cloruros en campo) | En la auditoría de planos y visitas de #519, el orden de incumplimientos sigue "mano de obra × invisibilidad" y no la importancia estructural | Falta la auditoría de campo; hoy solo hay cuantificación de gabinete (14–15,5 % del acero en riesgo) |
| **C. Sesgo de los datos** | El inventario registra amenaza × capacidad institucional de reporte | #629 A3 (días extremos sin reporte), #595, #381 (seguros), #377 (vivienda) | Los días de lluvia extrema sin reporte se concentran en municipios con **NBI alto** y **% de cabecera bajo**, y los eventos "ocultos" que predice la corrección aparecen en fuentes independientes | `DVT-SESGO-REP`: el sesgo de reporte explicó solo el 6 % del efecto Caribe (**NO_CONFIRMADA**). La teoría tiene que superar ese resultado propio, no ignorarlo |
| **D. IA y método** | Un agente que convierte sus hipótesis refutadas en reglas de abstención comete menos errores **graves** que uno que solo aprende de los aciertos | #578 (RVI), #593 (reglas en el chat y en los motores), #601, #613 (compuerta), #412 (banco de preguntas), #596 y #597 (registro) | En el banco de #412, StructAI con reglas comete menos errores graves con la misma tasa de aciertos. El costo esperado es responder menos (menor cobertura) | Todavía no está medido. La abstención y la predicción selectiva ya existen en aprendizaje automático; lo propio sería derivar las reglas de **refutaciones preregistradas** |

**Precisiones:**
- **Alcance geográfico de A.** La evidencia es de Colombia, con una réplica en Perú (`DVT-V1-PERU`). No se debe decir "regiones tropicales" en general hasta probarla fuera.
- **NBI.** Un NBI **alto** significa más necesidades básicas insatisfechas, es decir, más pobreza. Los municipios rurales pobres tienen NBI alto y % de cabecera bajo.
- **Originalidad de D.** "Lo más original para Latinoamérica" es una afirmación sin verificar. Hace falta una revisión de literatura (predicción selectiva, Chow 1970; clasificación con rechazo) antes de escribirlo en la tesis.

---

## Teoría A: parsimonia condicionada por la confiabilidad

### Enunciado

En problemas territoriales con pocos datos (n de decenas a cientos de unidades, inventarios con sesgo de reporte), agregar variables a un predictor dominante **no mejora la predicción fuera de muestra**, salvo que la variable nueva cumpla **las tres** condiciones siguientes:

1. **Confiabilidad.** Se mide con poco error frente a su varianza real. Si no, aplica la dilución por regresión (errores en las variables): el coeficiente se atenúa y el término agregado aporta más ruido que señal.
2. **Representatividad.** Se mide a la escala y en el lugar donde ocurre el proceso: el lote y no la cabecera, la microcuenca y no el municipio.
3. **Estimabilidad.** El número de eventos alcanza para estimar el parámetro nuevo sin que su varianza de estimación supere la reducción de sesgo (dilema sesgo-varianza).

Si se cumplen las tres, la teoría predice que la variable **sí** mejora. Por eso puede fallar en las dos direcciones: no se limita a predecir "nada funciona".

### Hallazgos que la apoyan (registro de hipótesis)

| Hallazgo | Qué se agregó | Resultado | Condición que falla |
|---|---|---|---|
| `DVT-INDICE-VIAL` (#155) | TWI y distancia a drenaje a la pendiente | ΔAUC −0,095 [−0,386; +0,091] | 1 y 3 (pocas vías averiadas) |
| `DVT-H2-273` | IGAC + estación IDEAM + cota al relieve | ΔAUC −0,06 [−0,12; +0,01]; **el IGAC municipal resta** | 1 y 2 |
| `DVT-SGC-UNGRD` | Mapa SGC (multicriterio) frente a la pendiente p90 | 0,76 frente a 0,78 | Ninguna se demuestra; el compuesto no aporta |
| `DVT-H3-273` | Hidrología + relieve al historial de averías | +0,04 [−0,02; +0,12] | 3 |
| `DVT-T3-CURVA-ED` | Curva lluvia–duración frente a un solo umbral D* | TSS +0,090 frente a +0,253 | 3 |
| `DVT-H2-ED-ONI` | Pendiente y ONI al umbral E–D | ΔTSS −0,031, **significativamente peor** | 3 |
| `DVT-H4A/H4B-ENSO` | ONI en el pronóstico de crecientes | Efecto real **dentro** de muestra (29 % de estaciones); **fuera** de muestra gana solo en 43 % | 3 (sobreajuste) |
| `DVT-CLIMA-NL` | No linealidad con rezagos ONI/TNA | Ningún no lineal supera al lineal estacional | 3 |
| `DVT-REG-B0` | Caudal específico constante frente a M2 (área, lluvia, pendiente) | Factor 1,81 frente a 1,75, y mejor calibrado | 3 |
| `DVT-NOEST`, `DVT-E1-PENDCAUCE`, `DVT-H3-TERMICO` | Región natural, pendiente del cauce, régimen térmico | Sin mejora fuera de muestra | 1 y 3 |
| `DVT-CHIRPS-B` | Corrección por cuantiles de CHIRPS | p99 −0,015 [−0,114; +0,142]; empeora el total | 1 (la corrección tiene su propio error) |
| `DVT-DEM30-350` | Relieve a 30 m en vez de 90 m | Δ −0,009 [−0,014; −0,003] | 1 (ruido del DSM a 30 m) |
| `DVT-ANOM-COMP`, `DVT-VALOR-INFO` | Modelos sofisticados de anomalías y de valor de la información | Ganancia nula o de 0,001 | 3 |
| `DVT-ACERO-262`, `DVT-REGIMEN-ACERO` | Modelos de precio frente al ingenuo | Ninguno supera al ingenuo | 3 |

### Hallazgos que la limitan o la contradicen (hay que explicarlos, no esconderlos)

| Hallazgo | Por qué importa |
|---|---|
| `DVT-H8-273` | La **misma** variable medida en el lote en vez de la cabecera cambia el AUC en +0,35. Apoya la condición 2 de forma rotunda, pero muestra que la representatividad pesa mucho más que la cantidad de variables. |
| `DVT-REG-CAUDAL` | Área + lluvia + pendiente sí supera al área sola: factor 1,75 frente a 1,88. La ganancia es modesta, con n grande (cientos de estaciones) y variables confiables. Es consistente con la teoría, pero la teoría no predijo la magnitud. |
| `DVT-REG-PEND` (#602) | En montaña el modelo con pendiente ganó en held-out (1,55 frente a 2,04) y solo no sobrevivió a Holm. Puede ser una ganancia real que la teoría debería haber previsto: pendiente confiable y n = 138. |
| `DVT-SUSC-MUN` | Un índice compuesto de susceptibilidad municipal logró AUC 0,90 fuera de muestra. **Es el contraejemplo más serio.** Hay que revisar si sus componentes cumplen las tres condiciones o si la teoría está incompleta. |
| `DVT-H3-LOG` | Una transformación (no una variable nueva) mejora +0,015. Queda fuera del alcance de la teoría. |

### Explicaciones rivales

1. **Baja potencia.** Nuestras pruebas son estrictas (preregistro, Holm con m = 28 y held-out). Tal vez las mejoras existen, pero son pequeñas y no las detectamos. La teoría A predice que la ganancia es **≤ 0** fuera de muestra cuando falla una condición; la baja potencia predice ganancias **> 0** pero no significativas. Distinguirlas exige mirar el signo y el tamaño de los IC, no solo el veredicto. De hecho, `DVT-H2-ED-ONI` y `DVT-DEM30-350` dan negativos significativos, cosa que la baja potencia no explica.
2. **Selección de lo que probamos.** Probamos sobre todo variables públicas de baja resolución. La teoría podría estar describiendo la calidad de los datos abiertos de Colombia y no un principio general.
3. **Techo del inventario.** Con un inventario sesgado (teoría C), ninguna variable física puede pasar cierto AUC. La parsimonia sería un efecto del techo.

### Novedad: qué ya se sabe

No es nueva como principio estadístico:
- dilución por regresión y errores en las variables;
- el dilema sesgo-varianza y los efectos de "menos es más" en heurísticas ([Gigerenzer y Brighton, 2009](https://sites.socsci.uci.edu/~lpearl/courses/readings/GigerenzerBrighton2009_HomoHeuristicus.pdf); [Brighton y Gigerenzer, 2015](https://core.ac.uk/download/210910194.pdf));
- la "robustez de los modelos lineales impropios" de Dawes (1979) y la "ilusión del progreso" de los clasificadores de Hand (2006). Estas dos referencias son conocidas, pero no las verifiqué en esta sesión.

En susceptibilidad a deslizamientos, la literatura suele señalar la pendiente como el factor más influyente, pero **no encontré** estudios que comparen sistemáticamente un modelo de solo pendiente con modelos compuestos ([ejemplo de ranking de factores](https://isprs-annals.copernicus.org/articles/X-5-W4-2025/377/2026/isprs-annals-X-5-W4-2025-377-2026.pdf)). Esa búsqueda sigue abierta: Google Scholar o Web of Science, con estudios de ablación.

**Lo que podría ser aporte propio:**
- las **tres condiciones operativas** como criterio *ex ante* para decidir si vale la pena agregar una capa en gestión del riesgo en Colombia;
- su verificación sistemática sobre más de 20 hipótesis preregistradas con resultados negativos publicados.

### Predicciones nuevas (registradas antes de ver los datos)

**P-A1 (#603, lluvia y deslizamientos en el Caribe).** El preregistro de #603 (comentario 7529936360) compara L1A con L5 en el held-out UNGRD 2023–24 (38 eventos). L1A es una logística con log1p(L1) y log1p(API15), con k = 0,90; L5 es la lluvia de 5 días.
- **Predicción de la teoría A:** L1A **no** cumple las condiciones de éxito.
- Concretamente: el IC95 del ΔAUC(L1A − L5) incluye 0 **o** p ≥ 0,0018.
- **Razón:** n de calibración de unas 230 unidades, API15 derivada del mismo CHIRPS con error propio (condición 1) y un parámetro más que estimar con pocos eventos (condición 3).
- **Falla si:** L1A pasa las 4 condiciones del preregistro.
- Registrada en el comentario 7539131000 de #603 el 2026-12-08, cuando la confirmatoria **todavía no se había corrido** (la descarga de CHIRPS 1998–2018 estaba en curso).

**P-A2 (#629 A2, arroyos).** Es la predicción en la dirección positiva, que hace falsable a la teoría.
- **Comparación:** la pendiente media de la **microcuenca** derivada del DEM (inventario F0) frente a la pendiente media **municipal** (`dem_poligonos_caribe.json`), cada una agregada a las excedencias de P48 para explicar la densidad de emergencias por arroyos.
- **Predicción de la teoría A:** la pendiente de microcuenca mejora el modelo y la municipal no. La condición 2 se cumple solo en la primera.
- **Falla si:** ambas mejoran por igual o ninguna mejora.
- Se preregistra en detalle junto con A2 de #629, antes de correr.

### Resultado de P-A1 y P-A2 (2026-12-09)

| Predicción | Resultado | Fuente |
|---|---|---|
| P-A1: L1A no pasa | **Se cumple.** ΔAUC −0,030 [−0,067; +0,002]; AUC 0,724 < 0,75 | `scripts/satelite/RESULTADOS_RESCATE_603.md` |
| P-A2: microcuenca sí, municipal no | **Falla.** Ambas mejoran: municipal ΔLL +7,21 [2,30; 12,98], `F_torr` +5,53 [1,50; 10,40] | `scripts/satelite/RESULTADOS_PA2_ARROYOS_629.md` |

**Fila aplicada:** "Se cumple / ambas mejoran igual".
- La escala de la medición no importó en la única prueba fuerte. La condición 2 (representatividad) **pierde su apoyo empírico**.
- Sin ella, la teoría se reduce a la dilución por error de medición y al dilema sesgo-varianza, que ya se conocen. **Hoy no tiene un aporte original demostrado.**
- Se publica el negativo. Una versión reformulada (condiciones 1 y 3) necesita una predicción **nueva**, preregistrada antes de ver datos. Ninguna de las dos pruebas se reinterpreta.
- Nada pasa a motores ni a reglas.

### Revisión exploratoria del 2026-12-29: balance de información

La teoría A sigue archivada. [`RESULTADOS_BALANCE_INFORMACION.md`](RESULTADOS_BALANCE_INFORMACION.md) reescribe las tres condiciones como una sola cuenta y revisa la tabla de apoyos:
- `DVT-REG-B0` **ya no cuenta como apoyo**: la lluvia sí mejoraba, pero la muestra no alcanzaba para verlo (explicación rival 1).
- La condición 3 no explica `DVT-H2-ED-ONI`, que empeoró con miles de eventos.

**Prueba con datos no vistos (Chile, 158 cuencas), 2026-12-29:** la cuenta acierta (H1) y fijar antes la confiabilidad decide mejor con 15 y 25 casos (H2), por 2 a 3 puntos. Falla que agregar sea barato con
muchos casos (H3): una lluvia de otro lugar, cuya relación cambia de signo entre zonas, empeora 11 % con 75. Ver [`RESULTADOS_CONFIABILIDAD_CHILE.md`](RESULTADOS_CONFIABILIDAD_CHILE.md). La teoría A sigue archivada.

**Segunda prueba, Brasil (585 cuencas) y Estados Unidos (527), 2026-12-29:** la cuenta vuelve a acertar (H1), pero la regla de decidir por confiabilidad no se confirma en ninguno (H2) y la alarma de cambio de signo se
descarta (H5). El error de fondo: la confiabilidad se midió contra la lluvia media anual, y una lluvia corta «poco confiable» explicaba mejor las crecientes. Ver
[`RESULTADOS_CONFIABILIDAD_BRASIL_EEUU.md`](RESULTADOS_CONFIABILIDAD_BRASIL_EEUU.md). La teoría A sigue archivada.

### Teoría A-v2: saturación de mecanismos físicos (enmienda exploratoria, 2026-12-09)

**Qué no cambia:**
- La teoría A **sigue archivada** y sus resultados no se reescriben.
- El held-out del Caribe queda **cerrado**.

**Enunciado de A-v2:** lo que agrega información fuera de muestra es representar un mecanismo físico. Una segunda medida del **mismo** mecanismo satura (no agrega), sin importar su escala.

**Origen:**
- Sale de P-A2: en el Caribe, el relieve sí mejoró, y la pendiente municipal y F_torr (Spearman 0,86) mejoraron por igual.
- Por eso no cuenta como evidencia hasta probarse con datos no vistos.

**Prueba:**
- Prerregistro en [`scripts/satelite/PRERREGISTRO_AV2_SATURACION.md`](../../scripts/satelite/PRERREGISTRO_AV2_SATURACION.md).
- Crecientes súbitas de 2019–2024 en la región **Andina** (principal), con la **Pacífica** y la **Orinoquía** como réplicas.
- Mismo NB2 de P-A2.
- La saturación se mide contra la mejor medida individual elegida en la calibración, con un margen δ = 0,05 nats por día-evento.

### Decisiones fijadas antes de evaluar P-A1 y P-A2

P-A1 es una predicción **débil**: la mayoría de los rescates de #601 no pasan, así que acertarla aporta poco. P-A2 es la prueba **fuerte**, porque predice un resultado positivo y específico.

**Definición de "mejora" en P-A2**, que se copia al preregistro de #629 A2:
- **Mejora:** la ganancia de log-verosimilitud fuera de muestra (held-out 2023–24) tiene IC95 > 0, con bootstrap por municipio, y pasa Holm dentro de la épica.
- **No mejora:** el IC incluye 0 o queda por debajo.
- **No concluyente:** el punto estimado es positivo, pero el IC incluye 0.
- **No evaluable:** potencia insuficiente, según el umbral que fije ese preregistro.

Los casos no concluyente y no evaluable **no cuentan a favor** de la teoría.

| P-A1 (L1A no pasa) | P-A2 (microcuenca sí, municipal no) | Lectura | Acción |
|---|---|---|---|
| Se cumple | Se cumple | Corroborada (no validada) | 1. Registrarla en `registro_hipotesis`. 2. Regla ADVERTIR en los motores territoriales: justificar las tres condiciones antes de agregar una capa. 3. Tercera predicción fuera de Colombia antes de generalizar. 4. Escritura para la tesis. |
| Se cumple | Ninguna mejora | La condición 2 no discrimina; queda solo el dilema sesgo-varianza conocido | Publicar el negativo. Sin aporte original: se elimina la condición 2. |
| Se cumple | Ambas mejoran igual | La escala de la medición no importa aquí | Publicar el negativo. Reformular con las condiciones 1 y 3, con una predicción **nueva**. |
| No se cumple (L1A pasa) | Se cumple | P-A1 refutada **tal como se escribió**; las condiciones 1 o 3 están mal formuladas | No se reinterpreta a posteriori que "API15 sí era confiable". El rescate de #603 pasa y cambia su regla. |
| No se cumple | No se cumple | Teoría A refutada | Registrarla como EN_CONTRA y publicar. Los hallazgos siguen valiendo sueltos. |

Nada de esto toca motores ni producción hasta que haya resultados.

### Qué pasaría con StructAI si la teoría resiste

- Una regla de diseño para los motores territoriales: antes de agregar una capa, **justificar las tres condiciones**. Si no se cumplen, se usa la variable dominante con su incertidumbre.
- La regla de abstención correspondiente sería: "no combine capas de baja resolución con datos de lote; use el dato de lote".

Nada de esto se integra sin las predicciones confirmadas.
