# Gobernanza de los motores publicados (#613 §3, #617)

Umbrales aprobados por Wilmer el 2026-12-07. Se aplican a todo motor con paquete de evidencia en `docs/evidencia/`.

## 1. Umbrales

| # | Qué se mide | Umbral | Acción |
|---|---|---|---|
| U1 | Errores críticos de frontera física o normativa | **0 %**: un solo caso confirmado basta | El motor pasa a **SUSPENDIDA** (503) hasta que una versión nueva lo corrija con su propio paquete |
| U2 | Abstención ante datos faltantes | **100 %**: con un dato mínimo faltante el motor se abstiene siempre | Un caso que devuelve un valor sin el dato mínimo cuenta como error crítico (U1) |
| U3 | Tasa de error en un benchmark completo | **Alerta si supera el 10 %** | Se abre un issue y decide el revisor; el estado no cambia solo |
| U4 | Deriva frente al paquete congelado | **Alerta si una métrica cambia más del 5 %** | Se abre un issue y decide el revisor; el estado no cambia solo |

### Definiciones
- **Error crítico de frontera física.** Una salida que viola una invariante física: valor negativo donde no puede serlo, FS que baja cuando la resistencia sube, capacidad que cae al alargar un pilote. La búsqueda adversarial de G2 (#617) es la que encuentra estos casos.
- **Error crítico de frontera normativa.** Un resultado que contradice un numeral de la norma citado en el paquete, verificado contra el PDF local.
- **Confirmado.** Reproducido con un caso a mano o con una prueba que falla. Un caso que solo cae en una banda `en_borde_dominio` no es un error: es el aviso funcionando.
- **Benchmark completo.** La batería entera del motor, no una muestra. Ejemplos: los casos NGL de licuación o las 257 estaciones de caudal.
- **Deriva.** El cambio relativo de la métrica principal del paquete (`evaluacion.valor`), o de cualquier caso de referencia del informe, al repetir la evaluación con el mismo código y datos nuevos. Ejemplo: una sensibilidad que baja de 0,965 a 0,91 cambia un 5,7 % y dispara la alerta.

## 2. Bandas de discontinuidad (#617 G2)

G2 encontró saltos que una incertidumbre de campo imperceptible basta para cruzar. Para esas zonas, Wilmer aprobó marcar `en_borde_dominio = true` con un aviso informativo. **El valor calculado no cambia.**

| Motor | Discontinuidad | Banda | Incertidumbre que la cruza |
|---|---|---|---|
| motor-geotecnia, capacidad portante (centrada y excéntrica) | Factor de profundidad: k = Df/B pasa a atan(Df/B) en Df = B (−6 % en q_ult) | 0,95 ≤ Df/B ≤ 1,05 | Tolerancia de excavación en Df |
| motor-licuacion SPT (v1 y v2) | Corte "no licuable" en (N1)60cs = 30 (a 29,99 el FS es 0,88; a 30,00 no se evalúa) | 28 ≤ (N1)60cs ≤ 32 | Error típico del conteo N del SPT |

## 3. Estado de los motores sin paquete

Los motores publicados antes de #613 **no tienen paquete de evidencia**. Por eso pasan a **CANDIDATA** hasta que completen el suyo.

Se marca como etiqueta, sin bloquear: el motor sigue respondiendo y la respuesta dice que es CANDIDATA. Bloquearlos detrás de `?experimental=1` apagaría la mayor parte de la API y de la web.

## 4. Revisión humana

- La decisión de pasar un motor a VIGENTE es del revisor. Un agente nunca la toma.
- Si el revisor aprueba en el chat, el agente puede **transcribir** esa aprobación textual en un comentario del issue #613. El comentario va rotulado como transcripción, y `revision_humana.enlace` apunta a él.
- El revisor puede ratificar o retirar la aprobación con un comentario propio. Si la retira, el paquete vuelve a CANDIDATA con una versión nueva.
