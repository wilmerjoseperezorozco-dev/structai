# S4: ¿la tecla de símbolos empeora la búsqueda? (#1531)

**Respuesta: no. Se cumple el criterio fijado antes de medir.**

| Cómo se escribe la magnitud | Ejemplo | Fragmento correcto entre los 8 primeros |
|---|---|---|
| Palabras | cuantía de refuerzo | 60 % |
| Tecla: nombre y símbolo | cuantía de refuerzo ρ | **72 %** |
| Símbolo suelto (exploratorio) | ρ | 56 % |

- **Criterio:** no perder más de 5 puntos frente a las palabras, con 95 % de confianza a un lado. El límite inferior dio +4 puntos.
- **Tecla contra palabras:** +12 puntos (IC 95 %: +2 a +22). Gana en 7 preguntas y pierde en 1.
- **Símbolo suelto contra palabras:** −4 puntos (IC 95 %: −20 a +12). No se puede afirmar que sirva igual, y por eso la tecla inserta también el nombre.

## Cómo se hizo

1. 50 preguntas con el hueco de la magnitud. Los fragmentos correctos se eligieron leyendo el corpus y se congelaron con una huella antes de buscar.
2. Se usó el recorrido real del chat: enrutado, búsqueda híbrida, fusión y reordenamiento, con el índice local de 27.263 fragmentos.
3. El paso que divide preguntas compuestas se dejó fuera, porque lo hace un modelo de lenguaje. Las 50 preguntas son de un solo tema.

## Límites

- Las preguntas y las anotaciones las escribió Claude. Falta que las revise un ingeniero.
- Las 50 preguntas usan una parte de las 51 magnitudes del diccionario.
- Mide si el fragmento aparece, no si la respuesta final es correcta.
- En 14 de las 50 preguntas no aparece ni con la tecla. Fallan las 4 de cuantía en elementos (muros, vigas, mampostería y columnas).
