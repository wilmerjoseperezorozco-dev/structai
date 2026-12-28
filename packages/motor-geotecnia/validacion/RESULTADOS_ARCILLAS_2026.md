# Resultados: 2.148 arcillas del mundo (#136)

Reglas fijadas antes en [PRERREGISTRO_ARCILLAS_2026.md](PRERREGISTRO_ARCILLAS_2026.md). Cifras en `arcillas_2026_resultados.json`.

**No es una calibración:** la base no trae asentamientos medidos.

## Suponer que la arcilla nunca estuvo más cargada

Asentamiento con σ'p = σ'0 dividido por el asentamiento con el σ'p medido (Cr/Cc de 0,1 y 0,2):

| Carga añadida | Mediana | Percentil 90 | Mediana entre sitios |
|---|---|---|---|
| 25 kPa | 10 y 5 veces | 10 y 5 | 10 y 5 |
| 50 kPa | 8,1 y 4,5 | 10 y 5 | 10 y 5 |
| 100 kPa | 2,2 y 2,0 | 10 y 5 | 2,6 y 2,2 |
| 200 kPa | 1,6 y 1,5 | 10 y 5 | 1,6 y 1,5 |

- La predicción (más de 2 veces con 50 kPa) se cumplió.
- El tope de 10 o 5 es aritmético: es Cc/Cr cuando la carga no alcanza σ'p. **Sale de la razón supuesta, no de los datos.** Lo que sí miden los datos es que, con 50 kPa, buena parte de estas arcillas no llega a σ'p.
- El error va hacia el lado seguro en asentamiento, pero puede imponer pilotes o mejoras que no hacen falta. **El ensayo de consolidación es el dato que más cambia el resultado.**

## Calidad de los datos

- **10 registros** de un sitio marino traen IP = 0 con LL = LP. Quedaron fuera y anotados en la ficha local.
- **101 de 2.138** tienen σ'p menor que σ'0. El motor los rechaza, como debe.
- **125 de 2.138** exigen un Gs fuera de 2,5 a 2,9 para estar saturados. La mediana es 2,76.
- LL − LP = IP se cumple en todos. El índice de liquidez publicado no coincide con el recalculado en **506**. No se corrigió nada: ninguna cuenta de arriba usa ese índice.
- Clases por la carta de plasticidad: 1.663 sobre la línea A y 475 debajo.

## Límites

- Hay 333 sitios y muchos registros por sitio: no son independientes.
- Ningún coeficiente del motor cambió.
