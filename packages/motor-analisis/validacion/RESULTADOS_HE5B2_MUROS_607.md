# Resultados HE5b2 (#607): diafragma con muros, con métrica normalizada

- **Prerregistro:** [`PRERREGISTRO_HE5B2_MUROS_607.md`](PRERREGISTRO_HE5B2_MUROS_607.md), en el comentario 7537309762 de #607.
- **Código:** congelado en 0f9bfb0 antes de correr (`he5b2_muros_607.py`, con pruebas en `tests/test_he5b2_muros.py`).
- **Corrida:** 2026-12-08, de 21:20 a 23:08, con `OMP_NUM_THREADS=2`.
- **Datos:** `he5b2_muros_607_resultados.json`.

## Veredicto: **NO PASA**

Los dos modelos salen REFUTADOS. Ningún dominio cumple en la búsqueda. El resultado **no es sensible a la malla**.

| E_losa = 0,5·Ec, aspecto < 3 | Error ≥ 5 % | Proporción | IC95 de Wilson | Error mediano | Veredicto |
|---|---|---|---|---|---|
| `muros`, búsqueda | 288 / 486 | 59,3 % | [54,8 %; 63,5 %] | 8,5 % | **REFUTADA** |
| `muros`, held-out nuevo, malla 1×1 | 295 / 540 | 54,6 % | [50,4 %; 58,8 %] | 6,1 % | REFUTADA |
| `muros`, held-out nuevo, malla 2×2 | 305 / 540 | 56,5 % | [52,3 %; 60,6 %] | 6,6 % | REFUTADA |
| `portico_muros`, búsqueda | 271 / 486 | 55,8 % | [51,3 %; 60,1 %] | 6,7 % | **REFUTADA** |
| `portico_muros`, held-out nuevo, malla 1×1 | 269 / 540 | 49,8 % | [45,6 %; 54,0 %] | 5,0 % | REFUTADA |
| `portico_muros`, held-out nuevo, malla 2×2 | 282 / 540 | 52,2 % | [48,0 %; 56,4 %] | 5,4 % | REFUTADA |

**Criterios 2 y 3.**
- Ningún candidato de la familia de 135 dominios tiene n ≥ 30, proporción ≤ 5 % y Wilson superior < 0,10. Por eso la confirmación en el held-out con Holm (p < 0,00172) no aplica.
- La regla de "sensible a la malla" no se activa: el veredicto del held-out completo es el mismo con las dos mallas.

**Sensibilidades (búsqueda):**

| E_losa | `muros` | `portico_muros` |
|---|---|---|
| 0,25·Ec | 341 / 486 (70,2 %) | 322 / 486 (66,3 %) |
| 1,0·Ec | 233 / 486 (47,9 %) | 216 / 486 (44,4 %) |

## Descriptivo (no cambia el veredicto)

### La métrica corregida aísla el efecto real

| Modelo | Cortante ≥ 5 % del basal | Mediana del cortante | Deriva ≥ 5 % de la máxima | Mediana de la deriva |
|---|---|---|---|---|
| `muros` | 53 / 486 | 0,8 % | 288 / 486 | 8,5 % |
| `portico_muros` | 44 / 486 | 1,3 % | 271 / 486 | 6,7 % |

- **El reparto del cortante entre muros** casi no cambia con el diafragma: la mediana es del 1 % del cortante basal. Los errores enormes de HE5b eran el artefacto de dividir por cortantes casi nulos.
- **Todos los fallos son de deriva.** El modelo rígido obliga a que todas las líneas de un piso se muevan igual que los muros. Con losa flexible, las columnas de gravedad alejadas de los muros se desplazan más. El rígido **subestima** su deriva.

### Dónde ocurre (búsqueda, `muros`)

| Grupo | Error ≥ 5 % | Mediana |
|---|---|---|
| 3 pisos | 158 / 162 | 58,7 % |
| 6 pisos | 96 / 162 | 7,4 % |
| 10 pisos | 34 / 162 | 1,6 % |
| Núcleo | 120 / 162 | 19,5 % |
| Extremos | 94 / 162 | 7,6 % |
| Extremos + centro | 74 / 162 | 4,1 % |
| t = 0,05 m | 111 / 162 | 15,3 % |
| t = 0,15 m | 81 / 162 | 5,7 % |

- En 10 pisos con extremos + centro, solo 3 de 54 edificios (`muros`) y 1 de 54 (`portico_muros`) superan el 5 %.
- El peor caso es de `muros`, núcleo, 3 pisos, L = 8 m, 9 vanos en Y y t = 0,05 m. Ahí la deriva de las columnas lejanas es 23 veces la deriva máxima del modelo rígido, y aun así la razón de A.3.6.7.2 (a) es 1,92, menor que 2.

### Malla

La malla 2×2 **aumenta** el error mediano del held-out en unos 0,4 a 0,5 puntos (`muros` de 6,1 % a 6,6 %; `portico_muros` de 5,0 % a 5,4 %). La malla gruesa de HE5 y HE5b **no exageraba** la flexibilidad de la losa. Si algo, la subestimaba un poco.

### Relación con A.3.6.7.2 (a) de la NSR-10 (p. A-47)

La norma da dos maneras de decidir si el diafragma es flexible:
1. Que la máxima deflexión horizontal del diafragma sea **más de 2 veces el promedio de sus deflexiones**.
2. Comparar la deflexión en el punto medio del diafragma con la de cada elemento vertical cargado con su masa aferente.

Este estudio implementa **solo la primera**, con el promedio tomado sobre los nodos de columna (sin los nodos de muro). Con esa lectura, la norma permitiría el rígido en 259 de los 288 edificios `muros` que fallan.

No se debe concluir que "la norma permite el rígido donde subestima la deriva" sin evaluar también el segundo procedimiento. El segundo compara contra los elementos verticales y probablemente clasificaría como flexibles muchos de estos casos. Queda como trabajo pendiente.

### Defecto del preregistro, declarado

La familia de dominios heredada de HE5 solo admite la forma N ≤ n0. Por eso **no puede expresar** "edificios altos". Los datos sugieren que es ahí donde el rígido funciona: 10 pisos con extremos + centro. La predicción del autor ("un dominio con N ≥ 6") era incompatible con su propia familia. Ese dominio **no se evalúa aquí**: hacerlo ahora sería ajustar después de ver los datos. Si se quiere probar, necesita un preregistro nuevo y un held-out nuevo.

## Consecuencia (según el preregistro)

- La advertencia y la recomendación de `AB-RVI-HE5-274` se quedan.
- Se precisa el mensaje: el cortante de los muros sí se reparte igual; lo que se subestima es la deriva de las columnas lejos de los muros, sobre todo en edificios bajos, con núcleo y con losas delgadas.
- Todo es análisis lineal, en plantas regulares y sin torsión accidental. Ningún resultado dice que un edificio sea seguro.

Este resultado es el insumo de la **teoría candidata E** (rigidez relativa losa–muro) en `docs/investigacion/TEORIAS_CANDIDATAS.md`.
