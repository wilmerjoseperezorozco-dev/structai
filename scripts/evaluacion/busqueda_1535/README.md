# Búsqueda de cuantías en el índice local (#1535)

> **Alcance (2026-12-24):** estas cifras miden solo el buscador. El chat mandaba la mayoría de estas preguntas a otro tema y no llegaban aquí. Ver [reparto_1540](../reparto_1540/README.md).

Porcentaje de preguntas cuyo fragmento correcto queda entre los 8 finales. Sin modelo de lenguaje y sin red.

| Conjunto | Antes | Ahora | Diferencia (IC 95 %) | Ganadas / perdidas |
|---|---|---|---|---|
| 50 de #1531, nombre y símbolo | 72 % | **82 %** | +10 (0 a 20) | 6 / 1 |
| 50 de #1531, solo palabras | 60 % | 70 % | +10 (2 a 18) | 5 / 0 |
| 50 de #1531, símbolo suelto | 56 % | 70 % | +14 (4 a 26) | 8 / 1 |
| 40 de reserva, congeladas antes de cambiar el código | 65 % | **77,5 %** | +12,5 (0 a 25) | 6 / 1 |

**Las 50 ya no son una prueba a ciegas:** se miraron sus fallas para diagnosticar. La reserva no se usó para ajustar, pero se midió dos veces.

## Las cuatro cuantías, con nombre y símbolo

| Pregunta | Antes | Ahora |
|---|---|---|
| Muros de concreto | no aparecía | puesto 4 |
| Vigas de pórticos especiales | no aparecía | puesto 5 |
| Muros de mampostería reforzada | no aparecía | **sigue sin aparecer** |
| Columnas de concreto (C.10.9.1) | no aparecía | **puesto 12, fuera de los 8** |

Solo con palabras, sin el símbolo, las cuatro siguen fallando.

## Causa

1. **Pesos léxicos (principal).** Una palabra rara («cuantía») pesaba igual que una común («concreto»).
2. **Fragmentación.** Al partir la norma, el fragmento perdía el título que decía «columnas» o «muros».
3. **Vocabulario.** La norma dice «elementos a compresión» donde se pregunta «columnas».
4. **La búsqueda por significado no ayuda** en las dos que fallan: su fragmento no está entre los 300 primeros.
5. **Los símbolos griegos no eran la causa:** ρ sí estaba indexada.

En mampostería el fragmento es una frase suelta, sin numeral ni la palabra «mampostería».

## Cambios

- BM25 (k1 1,2; b 0,75) en lugar de la copia de `ts_rank`, con peso 2 frente a la búsqueda por significado.
- Cada fragmento de la NSR-10 hereda los títulos de sus numerales superiores.
- Un símbolo agrega **todos** sus significados con peso 0,3. La lista se extrajo por programa y **no la ha revisado un ingeniero**.
- «Cuantía», «columna» y «viga» agregan las palabras de la norma con peso 0,4. En las 50 y en la reserva no cambió ningún total; en 14 preguntas de vocabulario pasó de 6 a 9 entre los 24 candidatos, y en desarrollo de 26 a 25 de 40.

**Aporte de los símbolos** en las 50: 80 % sin ellos y 82 % con ellos; con símbolo suelto, 68 % y 70 %. Es una pregunta en cada caso: no perjudica, pero no demuestra una mejora.

## Límites

- Perú, Ecuador y el respaldo por Supabase conservan el orden anterior.
- Se mide si aparece el fragmento, no si la respuesta final es correcta.
- Los parámetros se eligieron con 40 preguntas de desarrollo. Cualquier ajuste nuevo necesita preguntas nuevas.
- La primera consulta tarda cerca de 1 s más y cada búsqueda unos 4 ms más, medido en un PC.

`resultado.json` trae el puesto de cada pregunta en las dos vueltas.
