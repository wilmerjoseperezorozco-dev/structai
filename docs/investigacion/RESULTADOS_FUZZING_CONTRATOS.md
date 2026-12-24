# Resultado de FZ1–FZ3: dónde falla la abstención de los motores

Fecha: 2026-12-24. Reglas en el [preregistro](PREREGISTRO_FUZZING_CONTRATOS_2026-12.md). Código: `scripts/evaluacion/fuzzing_contratos.py`; datos: `fuzzing_contratos_resultados.json`. Todo sin red y en local, no contra producción.

| Hipótesis | Veredicto |
|---|---|
| FZ1: nada inválido entra y nada da error 500 | **NO CONFIRMADA** |
| FZ2: ningún campo desconocido se ignora | **NO CONFIRMADA** |
| FZ3: la compuerta detiene todo lo incompleto y deja pasar lo válido | **CONFIRMADA** |

| Ataque | Solicitudes | Fallos |
|---|---|---|
| A1 quitar un obligatorio | 1.642 | **0** |
| A2 campo desconocido | 387 | **134**, en 80 rutas |
| A3 `true` en un número | 1.312 | **585**, en 110 rutas |
| A4 NaN o infinito | 2.624 | **0** |
| A5 repetir | 272 | 12 respuestas difieren, solo en hora, duración o identificador |
| A6 número × 1000 | 1.070 | **1 error 500**; 266 pasan sin aviso |
| A7 quitar un opcional | 233 | 78 cambian el resultado sin aviso |

## Lo que se corrigió

**Bombeo daba error 500** con una altitud imposible (1.500 m escritos en milímetros): la presión atmosférica salía como número complejo. Ahora se rechaza por encima de 6.000 msnm, igual que en golpe de ariete, con prueba.

**Los 108 esquemas abiertos se cerraron después (#1506).** Repetido el mismo ataque sobre ese código: A2 pasa de 134 a 0 de 387, y A1, A4 y A6 quedan sin fallos ni errores 500. A3 pasó de 585 a 0 de 1.312 con una sola revisión en la entrada del API (#1507). El veredicto de FZ1 y FZ2 no cambia: mide el código anterior.

**Los supuestos se dicen (#1508).** La cabecera `X-StructAI-Supuestos` trae los valores por defecto del contrato y lo que el motor supone o no revisa cuando falta un dato. De los 78 casos de A7, la respuesta ya lo dice en 48. Los otros 30 son datos administrativos, partes del problema (cargas, eventos) o cálculos adicionales que no se pidieron; siguen contados en un trinquete, no resueltos.

**Lo imposible se rechaza (#1508).** Se pusieron cotas físicas en los motores de concreto, geotecnia, pilotes, laboratorio, vías, acueducto y resistencia. De los 266 casos de A6, 103 dan ahora 422 con el nombre del campo. Los otros 163 siguen pasando: son cálculos genéricos sin escala propia (estática, dinámica, análisis, dimensiones en resistencia de materiales), dinero, o datos donde mil veces más todavía existe (balasto en roca, caudal de una planta grande, cv de un limo). Las cotas son del orden de lo físicamente posible, no de lo recomendable: un valor raro pero real entra.

**Lo más grave que apareció:** en tablestaca y pantalla, con agua y sin peso unitario saturado, el motor usaba el peso húmedo sin decirlo, y el empuje del suelo podía salir menor que el real. El número no cambió; ahora lo advierte.

## La compuerta

`contrato_motor.compuerta.revisar_invocacion` lee el JSON Schema y responde LISTA, FALTAN_DATOS o RECHAZADA, con el nombre del campo. Detuvo las 2.029 solicitudes de A1 y A2 y dejó pasar las 272 válidas. En una medida no preregistrada, también detuvo las 1.312 de A3.

**Un error que apareció al usarla:** ante dos variantes posibles, elegía la que no tenía error de tipo aunque le faltaran y le sobraran campos, y eso escondía un `true` en `/cargas/avaluo`. Ahora compara el total de problemas; tiene prueba.

**No está conectada a ningún modelo.** Hoy ningún modelo invoca motores. Tampoco revisa rangos, y **no reconoce un dato inventado con buen formato**: eso exige rastrear cada argumento hasta lo que dijo el usuario (#1509).

## Error del instrumento

La primera corrida no vale. El limitador de solicitudes seguía encendido y devolvía 429, que el script contaba como rechazo correcto. Se apagó el limitador, el 429 pasó a contar como fallo y se repitió todo. Los números de arriba son de la segunda corrida.

## Límites

- Parte de las solicitudes grabadas: solo se atacan los campos que aparecen en ellas, y de cada lista, el primer elemento.
- Un campo a la vez. Las contradicciones entre campos quedan para la segunda ronda (#1510).
- Que un motor rechace bien no prueba que calcule bien.
