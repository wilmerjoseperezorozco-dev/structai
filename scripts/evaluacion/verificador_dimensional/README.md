# Verificador dimensional (#577)

`packages/construdata/verificador_dimensional.py` revisa las respuestas del RAG en dos frentes:
- **Coherencia símbolo–unidad**, por ejemplo `Vu = 358 kN·m`.
- **Respaldo con conversión contra el contexto.** Un mismo valor en otra unidad cuenta como respaldado. El mismo número con otra dimensión o con otro prefijo se marca como **cambio de unidad**.

Usa un álgebra de unidades propia, sin dependencias.

## Estado: apagado en producción

El interruptor es la variable `VERIFICADOR_DIMENSIONAL`:

| Valor | Efecto |
|---|---|
| `apagado` (por defecto) | No hace nada |
| `sombra` | Solo escribe en el log |
| `activo` | Agrega el campo aditivo `verificacion_dimensional` a la salida de `ask()` |

Criterio preregistrado en #577: se activa solo con **precisión ≥ 0,95 y recall ≥ 0,90** sobre **200 respuestas reales etiquetadas a mano**, la mitad con errores sembrados.

## Medición preliminar, que no es el criterio

`python sembrado.py` genera 200 frases sintéticas con semilla 577. La mitad trae errores sembrados de tres tipos:
- símbolo con dimensión equivocada;
- mismo número con otra dimensión;
- mismo número con otro prefijo.

| n | VP | FP | FN | VN | Precisión | Recall |
|---|---|---|---|---|---|---|
| 200 | 96 | 0 | 0 | 104 | 1,000 | 1,000 |

Es un **techo optimista**: las frases sintéticas usan la misma gramática que el extractor. Las respuestas reales traen redacción libre, unidades en palabras ("kilonewtons"), rangos ("entre 21 y 28 MPa") y cantidades calculadas que no están en el contexto. Esos casos se miden en la etiquetación real.

## Limitaciones conocidas

- Solo reconoce las unidades de la tabla `UNIDADES`. Si una unidad no está ahí, la cantidad no se revisa: el verificador no la marca, y tampoco la da por buena.
- `kg`, `t` y `ton` se tratan como masa y no se comparan con fuerza. Así, un `kg` usado como kgf no se revisa.
- `sin_respaldo` es informativo: el modelo pudo calcular el número a partir del contexto.
- No verifica que los numerales NSR-10 existan. Eso es otro detector, del hallazgo del piloto de #648.
