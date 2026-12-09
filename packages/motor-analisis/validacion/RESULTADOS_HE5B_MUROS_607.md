# Resultados HE5b (#607): diafragma rígido frente a semirrígido en sistemas con muros

Prerregistro: [`PRERREGISTRO_HE5B_MUROS_607.md`](PRERREGISTRO_HE5B_MUROS_607.md), fijado el 2026-12-08 y publicado en el comentario 7535660941 de #607 antes de correr. Código: `he5b_muros_607.py`. Datos: `he5b_muros_607_resultados.json`. Corrida del 2026-12-08: unos 980 s por variante, con `OMP_NUM_THREADS=2`.

## Veredicto: **NO PASA**

Los dos modelos salen REFUTADOS, ningún dominio de la familia preregistrada cumple en la búsqueda y la advertencia `AB-RVI-HE5-274` sigue igual. El prerregistro manda agregar una recomendación de usar el semirrígido.

| Modelo (E_losa = 0,5·Ec, aspecto < 3) | Error ≥ 5 % | Proporción | IC95 de Wilson | Error mediano | Veredicto |
|---|---|---|---|---|---|
| `muros` | 376 de 486 | 77,4 % | [73,4 %; 80,9 %] | 18,7 % | **REFUTADA** |
| `portico_muros` | 465 de 486 | 95,7 % | [93,5 %; 97,2 %] | 37,7 % | **REFUTADA** |

Criterios 2 y 3 del prerregistro:
- **Dominio:** ninguno de los 135 candidatos tiene n ≥ 30, proporción ≤ 5 % y Wilson superior < 0,10, en ninguno de los dos modelos (`dominio = null`). La confirmación en held-out no aplica.
- **Held-out completo (descriptivo):** `muros` 59 de 72 (81,9 %) y `portico_muros` 72 de 72 (100 %).

**Sensibilidades.** Ninguna cambia el veredicto.

| Variante | `muros` | `portico_muros` |
|---|---|---|
| E_losa = 0,25·Ec | 417 / 486 (85,8 %) | 476 / 486 (97,9 %) |
| E_losa = 1,0·Ec | 320 / 486 (65,8 %) | 439 / 486 (90,3 %) |
| Muro con corrección por cortante | 374 / 486 (77,0 %) | 465 / 486 (95,7 %) |

## Descriptivo (no cambia el veredicto)

### Qué componente del error falla

| Modelo | Cortante de muro ≥ 5 % | Deriva ≥ 5 % | Solo cortante | Solo deriva | Mediana cortante | Mediana deriva |
|---|---|---|---|---|---|---|
| `muros` | 127 | 368 | 8 | 249 | 1,7 % | 18,7 % |
| `portico_muros` | 294 | 398 | 67 | 171 | 8,5 % | 19,1 % |

- En `muros` el cortante que toma cada muro casi no cambia (mediana 1,7 %). Lo que falla es la deriva.
- En `portico_muros` fallan las dos.

| Grupo (`muros`) | Error ≥ 5 % | Error mediano |
|---|---|---|
| 3 pisos | 162 / 162 | 108 % |
| 6 pisos | 141 / 162 | 18,6 % |
| 10 pisos | 73 / 162 | 4,4 % |
| t = 0,05 m | 137 / 162 | 33,5 % |
| t = 0,15 m | 116 / 162 | 12,4 % |
| Núcleo | 143 / 162 | 36,9 % |
| Extremos + centro | 110 / 162 | 10,1 % |

### Diagnóstico: dos efectos mezclados en la métrica heredada de HE5

**1. Normalización por valores casi nulos (artefacto de la métrica).**
- **Deriva.** El error se normaliza piso a piso. En el piso 1 de un muro en voladizo la deriva es muy pequeña. Ejemplo: planta cuadrada, 6 pisos, t = 0,15 m.
  - Deriva del muro en el piso 1: 0,166 mm.
  - Deformación de la losa en su plano: unos 0,009 mm, que ya dan un 5,5 % de error.
- **Cortante.** En `portico_muros` el cortante del muro cruza por cero en los pisos altos, por la interacción muro-pórtico. Dividir por ese valor da errores de hasta 34 300 %. En HE5 esto no aparecía porque los pórticos solos no tienen esos ceros.

**2. Amplificación real de la deriva lejos de los muros (física, no artefacto).**
- Con diafragma rígido todas las líneas verticales de un piso se trasladan igual, así que la deriva máxima es la del muro.
- Con semirrígido, las columnas alejadas de los muros se desplazan más que los muros. La razón de A.3.6.7.2 (a) lo mide: mediana 1,11 y percentil 90 de 1,66.
- Una razón de 1,11 implica derivas locales del orden del 10 % mayores que las del rígido en esas líneas. Esa es la magnitud del error mediano de deriva.
- El efecto es mayor en edificios bajos, donde el muro es muy rígido frente a la losa, y con losas delgadas o muros concentrados en un núcleo.

**Consecuencia práctica (descriptiva).** A.3.6.7.2 (a) (NSR-10, p. A-47) solo exige tratar el diafragma como flexible si la razón supera 2.
- Por ese criterio, solo 29 de 486 edificios `muros` y 26 de 486 `portico_muros` serían flexibles.
- En los demás la norma permite el rígido, aunque la deriva de las líneas alejadas de los muros sea, en mediana, un 19 % mayor en el modelo semirrígido.

Esto no dice que la norma esté mal: el umbral de 5 % de HE5 es mucho más estricto que el factor 2 de la norma, y el análisis es lineal con una malla gruesa. Sí dice que, en edificios de muros, el rígido puede subestimar la deriva de las columnas de gravedad alejadas de los muros. Eso importa para la compatibilidad de deformaciones de esas columnas.

### Limitaciones que pesan en este resultado

- **Malla gruesa:** una membrana QM6 por vano. El muro se conecta a la losa solo en los dos nodos del vano. No hay estudio de convergencia, y la dirección del sesgo no se conoce.
- **Sin torsión accidental.**
- **Plantas regulares.**
- **Columnas de gravedad empotradas y continuas** en el modelo `muros`.

## Qué sigue

1. La regla `AB-RVI-HE5-274` mantiene la advertencia y agrega la recomendación preregistrada: con muros, usar el modelo semirrígido o verificar la deriva de las columnas alejadas de los muros.
2. Rescate nuevo con preregistro propio en [`PRERREGISTRO_HE5B2_MUROS_607.md`](PRERREGISTRO_HE5B2_MUROS_607.md). Tiene tres cambios:
   - una métrica que separa el artefacto del efecto real (cortante normalizado por el cortante basal y deriva normalizada por la deriva máxima del edificio);
   - un held-out nuevo, nunca evaluado;
   - un estudio de malla 2×2.
   Ese preregistro se escribió **después** de ver estos datos, y lo declara. Por eso su confirmación descansa solo en el held-out nuevo y cuenta como prueba adicional en la familia de Holm.
