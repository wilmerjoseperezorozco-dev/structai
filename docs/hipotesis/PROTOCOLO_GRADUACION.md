# Protocolo de Graduación: de hipótesis a motor determinista

Marco: **Ingeniería Verificable = RVI + DVT** ([identidad](../IDENTIDAD_RVI.md)).

- **DVT, Descubrimiento Verificable del Territorio:** datos satelitales, espectrales y abiertos → hipótesis preregistrada → veredicto.
- **RVI, Razonamiento Verificable de Ingeniería:** motores deterministas que calculan, citan y dicen que no.

La Graduación es el puente: una hipótesis confirmada pasa a ser motor. Una refutada pasa a ser regla de abstención. Ninguna se pierde.

Registro central: [`registro_hipotesis.json`](registro_hipotesis.json) → [`REGISTRO_HIPOTESIS.md`](REGISTRO_HIPOTESIS.md) (generado). El CI (`scripts/inventario/registro_hipotesis.py --verificar`) falla si:
- hay un informe de resultados sin registrar;
- una fuente o un motor citado no existe;
- las reglas publicadas no coinciden con el registro.

## 1. Ciclo de vida

```
idea → PREREGISTRO (criterio fijado antes de ver datos)
     → RESULTADO (veredicto contra el criterio, se publica salga como salga)
     → REGISTRO (una fila en registro_hipotesis.json)
     → destino: MOTOR · CANDIDATA_MOTOR · ABSTENCION · LIMITE · INFORMATIVA · ABIERTA
```

## 2. Veredictos admitidos

| Veredicto | Significado |
|---|---|
| CONFIRMADA | Cumple el criterio preregistrado. |
| NO_CONFIRMADA | No lo cumple, o el intervalo cruza el umbral. |
| EN_CONTRA | Significativo en la dirección contraria (por ejemplo ENSO fuera de muestra, H4b). |
| NO_CONCLUYENTE | El intervalo cae en la zona de indiferencia. |
| DESCRIPTIVA / EXPLORATORIA | No era confirmatoria; genera hipótesis, no confirma nada. |
| VALIDACION | Un motor contra un ejemplo o base publicada. |
| NO_EVALUABLE | No se pudo evaluar (datos o acceso). |

## 3. Requisitos para graduar una hipótesis como motor

Todos son obligatorios:

1. **Veredicto confirmatorio** (CONFIRMADA o VALIDACION) contra un criterio preregistrado, con el intervalo del lado correcto del umbral.
2. **Validación fuera de muestra:** otra región, otro periodo o un ejemplo publicado independiente. La validación aleatoria no cuenta (#349: infla el AUC en 0,06).
3. **Supera a la línea base simple.** Si la pendiente sola, el historial o «igual al mes anterior» rinden lo mismo, se gradúa la línea base, no el modelo complejo (lecciones de H3 y SGC frente a UNGRD).
4. **Función determinista:** las mismas entradas dan la misma salida; no depende de una consulta en vivo ni de un modelo de lenguaje.
5. **Contrato tipado** (`extra="forbid"`) con valor, unidad, ecuación o regla, fuente, supuestos y `en_borde_dominio`.
6. **Ámbito de validez codificado:** región, escala (lote o municipio), rango de entradas y periodo. Fuera de ese ámbito, el motor aplica las reglas de abstención de su hipótesis.
7. **Pruebas literales:** al menos un caso reproducido a mano desde el informe de resultados; y monotonía o invariancias cuando correspondan.
8. **Lenguaje:** orienta y no autoriza; sin «alerta oficial» ni afirmaciones de que algo es seguro; métricas con su intervalo.
9. **Registro actualizado:** `destino = MOTOR` y `motor = <ruta>`, con el número del PR.
10. **Paquete de evidencia** en `docs/evidencia/` (#613), con los hashes de código, datos, configuración e informe. El motor pasa a VIGENTE solo con revisión humana enlazada; mientras tanto es CANDIDATA.

Si cumple 1, 3 y 4 pero le falta 2 o 6, queda como **CANDIDATA_MOTOR** con un issue abierto que dice qué falta.

## 4. Una hipótesis que falló enseña a decir que no

Toda hipótesis NO_CONFIRMADA, EN_CONTRA o NO_CONCLUYENTE que alguien pueda usar mal recibe una **regla de abstención**:

| Acción | Cuándo usarla | Ejemplo |
|---|---|---|
| ABSTENERSE | El resultado sería engañoso; se dice qué dato falta. | H8: alarma de nivel freático con la cabecera → «sin el punto del lote no la evalúo» |
| NO_PREDECIR | La relación existe dentro de la muestra pero no pronostica. | H4b: ENSO y crecientes |
| ADVERTIR | Se puede dar el resultado, con su límite. | H5: Aa para priorizar riesgo municipal |

Cómo se programa:
- La regla vive en la hipótesis (`regla.cuando`, `regla.mensaje`).
- Se publica en `contrato_motor/reglas_abstencion.json`.
- Motores y chat la consultan con `contrato_motor.abstencion.reglas_aplicables(contexto)`.
- **Una clave ausente no activa la regla:** no se asume lo que el usuario no dijo.

Reglas del mensaje:
- Dice qué no se hace, por qué (con el número medido) y qué hacer en su lugar.
- Cita la hipótesis.
- Nunca promete que algo es seguro.

## 5. Repetir y reabrir

Un resultado negativo no es definitivo. Se reabre con un **nuevo** preregistro cuando cambia algo que el informe señaló como limitante (más datos, otra resolución, otra región). El veredicto anterior no se edita; se agrega una hipótesis nueva que lo cite.

**Enmienda #604 (aprobada por Wilmer el 2026-12-07).** Un negativo también se puede reabrir sin datos nuevos, pero solo si se cumplen las cuatro condiciones:

1. hay **datos nuevos**, **o** una **estratificación mecanística nueva** escrita en el preregistro antes de mirar los datos: el mecanismo físico y el umbral que separa los estratos;
2. se corrige por comparaciones múltiples con **Holm** en la familia declarada en la épica (para el rescate de las 28 reglas, la familia de #601);
3. el resultado confirmatorio sale de un **held-out reservado** que no se usó para elegir el estrato; sin held-out, el resultado se publica como **exploratorio** y no gradúa;
4. la comparación es contra la **línea base estratificada** del mismo estrato, no contra la línea base global.

**Condicionada a cada motor rescatado:** la enmienda autoriza intentar el rescate, no publicarlo. Cada estrato rescatado cumple los 10 requisitos del §3 por separado, con su propio paquete de evidencia, y queda CANDIDATA hasta su revisión humana. Mientras un rescate no gradúe, la regla de abstención original sigue activa sin cambios.

## 6. Responsables

- **Claude:** registrar, generar, graduar y abrir issues.
- **Wilmer:** decide los criterios que la norma o el preregistro no fijan, y aprueba lo que toca producción.
- **Codex:** audita (protocolo #573).
