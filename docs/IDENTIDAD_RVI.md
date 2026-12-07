# Ingeniería Verificable: RVI + DVT

> **El lenguaje propone, la ecuación verifica, el ingeniero firma.**

StructAI tiene dos ciclos bajo un mismo marco, **Ingeniería Verificable**:

| Ciclo | Qué hace | Pieza central |
|---|---|---|
| **RVI, Razonamiento Verificable de Ingeniería** | Calcula, cita la norma y dice que no cuando falta un dato. | Motores deterministas (`packages/motor-*`) |
| **DVT, Descubrimiento Verificable del Territorio** | Con datos satelitales, espectrales y abiertos plantea hipótesis preregistradas y las confirma o las descarta. | [Registro central de hipótesis](hipotesis/REGISTRO_HIPOTESIS.md) |

El puente entre los dos es el [protocolo de Graduación](hipotesis/PROTOCOLO_GRADUACION.md):
- una hipótesis confirmada y validada fuera de muestra se gradúa como motor determinista;
- una que falla se convierte en **regla de abstención** (`contrato_motor/abstencion.py`) que enseña a StructAI a decir que no.

## RVI

RVI es la arquitectura de razonamiento de StructAI. Un modelo de lenguaje entiende la pregunta, elige el dominio y redacta la respuesta. Los números los calculan motores deterministas atados a la norma, y cada valor lleva su ecuación, su unidad y su numeral. El sistema responde con la norma del país correcto, y si falta un dato lo dice en vez de inventarlo.

En la literatura, esta familia se llama **IA neuro-simbólica**: aprendizaje estadístico para el lenguaje y reglas exactas para el cálculo.

Épica de seguimiento: #578.

## Qué no es

- **No es un modelo grande entrenado desde cero.** El corpus propio tiene unos 5–8 millones de tokens. Un modelo de 1 000 millones de parámetros necesitaría unos 20 000 millones de tokens (regla de Chinchilla, 20 tokens por parámetro). El límite son los datos, no el cómputo. Por eso el aprendizaje se concentra donde los datos alcanzan: enrutador, embeddings y, más adelante, adaptación ligera (LoRA) con ejemplos verificados por los motores (#296, #179).
- **No es una mezcla de expertos (MoE) en sentido estricto.** Ese término describe una red neuronal que reparte cada token entre subredes entrenadas juntas. En RVI los expertos son motores exactos y corpus por norma, y no tienen parámetros aprendidos.
- **No es una IA autónoma.** Orienta y no autoriza; la verificación y la firma del diseño corresponden al profesional responsable (Ley 400 de 1997).

## Los cuatro principios

| Principio | Qué significa | Estado hoy | Dónde se mide |
|---|---|---|---|
| **1. Cálculo con oráculo** | Ningún número de diseño sale del modelo de lenguaje: lo calcula un motor determinista. | Parcial. Los motores calculan; en las respuestas en texto todavía puede aparecer un número del modelo (hay un detector de alucinación numérica). | #576, #577, #580 |
| **2. Trazabilidad** | Cada paso del cálculo lleva valor, unidad, numeral y ecuación, y el resultado se puede recomponer desde sus pasos. | Parcial. Salidas tipadas con referencias en todos los motores; la memoria de cálculo paso a paso (#275) solo en el orquestador 3D. | #579, #577 |
| **3. Jurisdicción dura** | Responde con la norma del país y la versión vigentes, o dice que no las tiene. Nunca rellena con otra jurisdicción sin avisar. | Implícita: cada país está en su propia tabla. Falta el filtro explícito por metadatos antes de la búsqueda vectorial. | #583, #584, #107 |
| **4. Saber decir que no** | Si falta un dato, lo pide; si el cálculo no se puede hacer, lo dice; no inventa parámetros locales. | Parcial. Los motores responden 422 indicando el dato que falta (R2 de `PROTOCOLO_CALIDAD.md`); la abstención del modelo de lenguaje está en investigación. | #585, #535, #374 |

## Las capas

1. **Comprensión:** normalización de la consulta con el diccionario regional (#584) → enrutador de dominio (#169) → filtro de jurisdicción (#583).
2. **Evidencia:** recuperación por norma, vectorial y léxica exacta por numeral (#589).
3. **Cálculo:** motores deterministas con contrato tipado (`packages/motor-*`), encadenables (#576).
4. **Verificación:** verificador dimensional (#577), recomposición desde la memoria (#579) y detección de errores sembrados (#581).
5. **Respuesta:** el modelo de lenguaje redacta con lo calculado y recuperado, cita numerales y declara lo que no verifica.

## Cómo aprende sin un modelo gigante

Los motores sirven de oráculo: generan problemas resueltos y verificados sin pagar anotadores (#580). A eso se suman errores sembrados (#581), fallas reales documentadas (#582), preguntas sin respuesta (#585) y, con consentimiento, el uso real recomputado por los motores (#586).

Lo sintético sirve para enseñar cálculo y razonamiento en cadena. **No** reemplaza las preguntas reales: en E1e (#169), las preguntas generadas bajaron el enrutador de 53 % a 43 % estricto, y 38 preguntas reales lo subieron a 79 %.

## Vocabulario

| Usar | Evitar | Por qué |
|---|---|---|
| **verificable** (el cálculo se puede rastrear y recomputar) | "validado", cuando no lo está | **Validado** se reserva para motores que reproducen un ejemplo publicado independiente dentro de su tolerancia preregistrada. |
| orienta, apoya la revisión | "garantiza", "certifica", "aprueba" | La firma es del ingeniero responsable. |
| neuro-simbólico, razonamiento verificable | "MoE", "IA autónoma", "modelo de frontera" | No describen lo que es StructAI. |
| "no tengo ese dato", "necesito X" | rellenar con un valor típico | Principio 4. |

## Pendiente antes de usar el nombre fuera del repositorio

Antes de ponerlo en un logo, una publicación o una presentación comercial, verificar en el registro de marcas de la SIC y en buscadores que "RVI" y "Razonamiento Verificable de Ingeniería" no estén en uso por otra organización.
