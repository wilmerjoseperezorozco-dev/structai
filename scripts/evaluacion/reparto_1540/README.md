# Reparto de las preguntas del chat (#1540)

Preguntas cuyo fragmento correcto queda entre los 10 que recibe el asistente, **contando el reparto entre temas**. Sin modelo de lenguaje.

| Conjunto | n | Antes | Ahora |
|---|---|---|---|
| 50 de #1531, nombre y símbolo | 50 | 10 (20 %) | **43 (86 %)** |
| 50 de #1531, solo palabras | 50 | 7 (14 %) | 36 (72 %) |
| Desarrollo de #1535 | 40 | 12 (30 %) | 25 (62 %) |
| Reserva de #1535 | 40 | 7 (18 %) | 32 (80 %) |
| Otros temas (#352: ordenamiento, contratación, geotecnia, vías) | 120 | 46 (38 %) | **117 (98 %)** |

Las 55 preguntas de precios del banco siguen yendo a precios; antes una se desviaba.

**Corrige lo publicado en #1531 y #1539:** el 72 % y el 82 % medían solo el buscador, entre los 8 primeros. Quien usaba el chat recibía cerca del 20 %.

## Qué se cambió

- El parecido con un tema ya no excluye las normas. Solo manda a precios, Perú o Ecuador si una palabra lo confirma.
- Una palabra clave busca en el motor **y** en las normas: 19 de 19, frente a 10 de 19 solo en el motor.
- Las siglas cuentan solo como palabra completa.
- Citar la NSR-10 manda sobre las palabras de los motores. Norma y precio en la misma pregunta se responden juntas.
- Las cuantías de columnas, vigas, muros y mampostería traen siempre sus artículos (`articulos_fijos.py`). Es una lista escrita a mano: **no entra en las cifras de la tabla**.
- Se quita de la respuesta cualquier título de la NSR-10 que no exista.

## Límites

- «Ahora» se calcula con el reparto nuevo sobre las búsquedas ya corridas por cada camino (`resultado.json`), no con una segunda corrida completa.
- Las reglas se eligieron viendo estos conjuntos, así que las cifras no son una prueba a ciegas.
- Mide si llega el fragmento, no si la respuesta es correcta.

## Prueba con el modelo real

Las cuatro preguntas de cuantía se hicieron por el mismo camino del chat (`ask_delegado`, `gpt-oss-120b`), una vez cada una, en un PC y no en producción. Los valores se cotejaron con el PDF oficial: columnas 0,01–0,04; muros 0,0012–0,0015 vertical y 0,0020–0,0025 horizontal; mampostería 0,0007 por dirección y 0,0020 la suma; vigas DES máx(0,25·√f'c/fy ; 1,4/fy) y 0,025. Son cuatro respuestas, no una tasa de acierto.
