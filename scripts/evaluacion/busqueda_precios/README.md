# Examen de la búsqueda de precios

Mide si `buscar_precios_apu` encuentra la fila correcta, sin modelo de lenguaje.

- **Grupo M:** 26 preguntas escritas a mano, como las haría un usuario, con el patrón que debe aparecer.
- **Grupos I, A y N:** 40 insumos, 30 actividades y 30 artículos de catálogo nacional tomados al azar (semilla 1599) de la copia local de la base.
- **Medida:** la fila correcta aparece entre las primeras 8 (y entre las primeras 3). Se mide con la función que usa el chat.
- **Ajuste y prueba:** las pares ajustan; las impares se miran una sola vez, al final.
- **Regla fijada antes:** se adopta el cambio si en la mitad de prueba M sube y ningún otro grupo baja más de una pregunta.

Uso: `python examen.py CARPETA_PARQUET pares|impares|todas`. Consulta la base real con `SUPABASE_*` del entorno.

## Resultado (2026-12-27)

Aciertos entre las primeras 8 filas, antes y después de `packages/structai/relevancia_precios.py`:

| Grupo | Ajuste, antes | Ajuste, después | Prueba, antes | Prueba, después |
|---|---|---|---|---|
| M, escritas a mano | 11 de 13 | 12 de 13 | 11 de 13 | 13 de 13 |
| I, insumos | 18 de 20 | 20 de 20 | 19 de 20 | 20 de 20 |
| A, actividades | 12 de 15 | 15 de 15 | 15 de 15 | 15 de 15 |
| N, nacional | 15 de 15 | 15 de 15 | 15 de 15 | 15 de 15 |

Se cumple la regla y se adopta. Cuesta una consulta corta más a la base, cerca de 0,3 s. Los grupos I, A y N usan el nombre exacto: son más fáciles que
una pregunta real. Las preguntas de M las escribió quien hizo el cambio, y tres ya se sabía que fallaban o acertaban. «Demoler un andén de concreto» sigue
sin encontrarse.

**Corrección posterior (2026-12-27).** Una prueba real mostró que «precio del ACPM» no traía nada: la base escribe «A.C.P.M.». Se unen las siglas con puntos y se
agrega ese sinónimo. El examen repetido da los mismos aciertos en las dos mitades. No sirve como prueba nueva: ya se habían visto.
