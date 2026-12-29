# Resultados E4 (#642): R_piso en plantas irregulares con al menos dos líneas de muros. **E4.1 se cumple, E4.2 no**

- **Prerregistro:** [`PRERREGISTRO_TEORIA_E4.md`](PRERREGISTRO_TEORIA_E4.md), publicado en #642 (comentario 7553732256) antes de generar los edificios.
- **Código:** `teoria_e4_dos_lineas.py`, congelado; se corrió una sola vez, el 2026-12-09, en 368 s.
- **Datos:** `teoria_e4_resultados.json`.

## Veredicto (conjunto principal: 384 edificios irregulares, 768 pares, 454 con error ≥ 5 %)

| Predicción | Criterio | Resultado | ¿Cumple? |
|---|---|---|---|
| E4.1 | AUC ≥ 0,90 y límite inferior del IC95 > 0,85 | **0,915**, IC95 [0,897; 0,933] | Sí |
| E4.1 | Exactitud balanceada con R* ≥ 0,80 | 0,815 (sensibilidad 0,742, especificidad 0,889) | Sí |
| E4.2 | Límite inferior del IC95 de ΔAUC > −0,03 frente al cociente A.3.6.7.2 (a) del semirrígido | −0,032, IC95 [−0,053; −0,012]. La norma con el modelo semirrígido da AUC 0,947 | **No** |

**Consecuencia, según la tabla preregistrada (E4.1 se cumple, E4.2 falla):**
- En plantas 2P y 3P con dos o más líneas de muros por dirección, R_piso **solo sirve como filtro**: separa bien, pero peor que la verificación de la norma con el modelo semirrígido.
- **La abstención del motor en plantas irregulares no cambia.**

## Descriptivo (no cambia el veredicto)

| Subconjunto irregular | n pares | AUC de R_piso | AUC de la norma con el semirrígido | Sensibilidad | Especificidad |
|---|---|---|---|---|---|
| Extremos | 192 | 0,983 | 0,990 | 0,88 | 0,93 |
| Núcleo | 192 | 0,999 | 0,992 | 0,63 | 1,00 |
| Núcleo excéntrico | 192 | 0,963 | 0,859 | 0,76 | 1,00 |
| Extremos desplazados (nueva) | 192 | 0,919 | 0,900 | 0,76 | 0,81 |
| Planta en L sin abertura | 256 | 0,927 | 0,965 | 0,75 | 0,90 |
| Con abertura | 512 | 0,909 | 0,937 | 0,74 | 0,88 |

**Hallazgo que obliga a corregir un mensaje.** En esta malla nueva, el control de plantas **regulares** (128 edificios) dio AUC 0,882 [0,840; 0,918] y sensibilidad 0,72. En E1 había sido 0,951 y 0,87.
- Es descriptivo y no reabre E1.
- Pero muestra que en otras combinaciones de N, L, ny y t el umbral deja pasar más casos con error.
- El mensaje del motor decía «cerca de 1 de cada 8 casos con error ≥ 5 % queda bajo el umbral». Se cambia a **«entre 1 de cada 8 y 1 de cada 4»**, con esta referencia.

## Límites

- Análisis lineal sin torsión accidental.
- 3 vanos en X.
- Un solo tipo de L y de abertura.
- Ningún resultado dice que un edificio sea seguro.
