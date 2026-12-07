# Resultados G2 (#617): búsqueda adversarial de violaciones de invariantes en los motores

**Fecha:** 2026-12-07. **Preregistro:** comentario en #617, publicado antes de correr.
**Script:** `buscar_fallas.py`, con semilla 7 y 20 000 evaluaciones por función y estrategia. Corre en 5 s en CPU.
**Datos crudos:** `resultados_g2_antes_arreglo.json` y `resultados_g2_despues_arreglo.json`.

## Veredicto preregistrado

La regla era: B (adversarial) gana si encuentra al menos una violación distinta de clase (i) o (ii) que A (aleatoria) no encuentra, en al menos 2 de las 5 funciones.

| Función | Lo que B encontró y A no | Clase |
|---|---|---|
| 2. Zapata excéntrica | eL: Q_ult sube 0,2 % al aumentar la excentricidad | (ii) |
| 4. Licuación v2 | FS baja de N = 0 a N = 0,5; salto de FS al cruzar (N1)60cs = 30 | (ii), (ii) |
| 3. Consolidación | U(Tv) en Tv ≈ 0 | (iii), no cuenta |

**Resultado: se cumple, pero por poco** (2 de 5). En el pilote, A encontró más regiones (11) que B (6). Con estos motores el muestreo aleatorio ya encuentra casi todo, y el buscador adversarial aporta en las regiones angostas, como un umbral o el cruce de L' con B'.

## Hallazgos reproducidos a mano

| # | Hallazgo | Reproducción | Clase | Acción |
|---|---|---|---|---|
| 1 | Capacidad portante: q_ult cae 6 % al pasar de Df = B⁻ a Df = B⁺ | q = 1268,1 → 1191,8 kPa con Df/B = 1 ± 1e-9 | (ii): el factor de profundidad de Hansen/Vesić usa Df/B si Df ≤ B y atan(Df/B) si Df > B. **Declarado antes de correr** | Proponer `en_borde_dominio` cerca de Df/B = 1 (criterio de Wilmer) |
| 2 | Zapata excéntrica: Q_ult crece con eL cuando L' se acerca a B' | eL 0,4031 → 0,4051: Q 2,412 → 2,423 kN | (ii): el área efectiva de Meyerhof cae menos de lo que suben los factores de forma de Vesić | Documentar; caso con Q_ult ≪ V (la zapata ya no cumple) |
| 3 | Licuación: FS baja de N = 0 a 0,5 | CRR(0) = 0,04910 > CRR(0,5) = 0,04855 (Rauch/NCEER) | (ii): mínimo de la curva publicada; efecto < 2 % en N < 1 | Documentar |
| 4 | Licuación: FS = 0,88 con (N1)60cs = 29,99 y "no licuable" con 30,00 | ΔN(15,4 %) lleva N de 26,6 a 29,99999 | (ii): el corte N ≥ 30 es convención de NCEER | Proponer `en_borde_dominio` cerca de 30 (criterio de Wilmer) |
| 5 | **Pilote SPT: el fuste salta hacia abajo al pasar de 10 a 11 subtramos** (L = 5,00 → 5,01 m) y queda **0,3 % por encima** de la integral fina (463,53 frente a 462,13 kN) | Integral de punto medio con 20 000 subtramos | **(i) error numérico del motor** | **Corregido en este PR:** malla fija de 0,1 m en profundidad absoluta. La violación baja de 3,6e-4 a 5e-7 |
| 6 | Pilote: después del arreglo, la capacidad total sigue bajando ~5e-7 por cm | La punta limitada a 0,4·N1 cae con CN(σ'v) más rápido de lo que suma el fuste | (ii): Meyerhof en CCP-14, profundidad crítica | Documentar |
| 7 | U(Tv) "discontinua" en Tv = 0 | U(0) = 0: la métrica relativa divide entre 0 | (iii) | Ajustar la métrica (salto absoluto cuando f ≈ 0) |

## Lo que no se encontró

En 20 000 evaluaciones por función no apareció ninguna violación en estas propiedades:
- la monotonía de q_ult en c y φ;
- la continuidad en φ y en el nivel freático;
- la consistencia entre la función excéntrica y la general con H = e = 0;
- la monotonía y la continuidad del asentamiento primario, incluido el cruce de σ'p;
- FS de licuación frente a amax y Mw;
- el pilote frente a N60 y D.

Esto es evidencia de que esos invariantes se cumplen en el dominio barrido, no una demostración.

## Límites

- Solo 5 funciones y los invariantes elegidos. Los motores estructurales grandes (3D, columnas) quedan para una segunda ronda.
- El umbral de continuidad (1 %) deja pasar saltos menores.

**Pendiente para Wilmer:** marcar `en_borde_dominio` cerca de Df/B = 1 y de (N1)60cs = 30. Es un criterio no normativo.
