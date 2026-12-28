# Resultados E3 (#642): R_piso en plantas irregulares y núcleos reales — **NO PASA**

- **Prerregistro:** [`PRERREGISTRO_TEORIA_E3.md`](PRERREGISTRO_TEORIA_E3.md), publicado en #642 (comentario 7553219857) antes de generar los edificios.
- **Código:** `teoria_e3_irregular.py`, congelado. Se corrió una sola vez, el 2026-12-09, en 159 s.
- **Datos:** `teoria_e3_resultados.json`, con 512 edificios (1 024 pares edificio-dirección); 640 de los pares tienen error ≥ 5 %.

## Veredicto

| Predicción | Criterio | Resultado | ¿Cumple? |
|---|---|---|---|
| E3.1 | AUC ≥ 0,90 y límite inferior del IC95 > 0,85 | **0,571**, IC95 [0,511; 0,629] | No |
| | Exactitud balanceada con R* = 0,008451 ≥ 0,80 | 0,683 (sensibilidad 0,848, especificidad 0,518) | No |
| E3.2 | Límite inferior del IC95 de ΔAUC > −0,03 frente al cociente de A.3.6.7.2 (a) | −0,042, IC95 [−0,059; −0,023]. El cociente de la norma tampoco discrimina bien: AUC 0,612 | No |

**Consecuencia, según la tabla preregistrada:** la advertencia propuesta (R_piso > R* → recomendar el modelo semirrígido) queda **solo para plantas regulares**. En plantas irregulares rige una regla de abstención: "R_piso no aplica; use el modelo semirrígido". Se registra como límite.

## Descriptivo (no cambia el veredicto)

| Disposición | Forma | Fracción con error ≥ 5 % | AUC de R_piso | Sensibilidad | Especificidad |
|---|---|---|---|---|---|
| Extremos | rectangular | 0,43 | 0,985 | 1,00 | 0,82 |
| Extremos | L | 0,59 | 0,924 | 0,83 | 0,89 |
| Núcleo | rectangular | 0,69 | 0,984 | 0,77 | 1,00 |
| Núcleo | L | 0,72 | 0,978 | 0,74 | 1,00 |
| Núcleo excéntrico | rectangular | 0,95 | 0,910 | 0,82 | 1,00 |
| Núcleo excéntrico | L | 0,92 | 0,944 | 0,85 | 1,00 |
| **Asimétrica** | rectangular | 0,35 | **0,552** | 1,00 | **0,00** |
| **Asimétrica** | L | 0,35 | **0,549** | 1,00 | **0,00** |

**El fallo se concentra en los muros asimétricos.**
- Cuando todos los muros paralelos a la carga están en una sola línea, la viga equivalente queda con **un solo apoyo**. Es un mecanismo y R_piso se dispara (mediana del orden de 10¹⁰).
- En el edificio real, la rotación la resisten los muros perpendiculares (torsión), que el cálculo a mano no representa.
- Es una falla de **definición** de la regla, no de la física de las otras disposiciones.
- El cociente de la norma, calculado con el modelo de elementos finitos, tampoco discrimina en ese grupo (AUC 0,61).

**Fuera de los muros asimétricos, R_piso siguió funcionando** con la planta en L, la abertura de losa y el núcleo excéntrico:
- AUC 0,938 frente a 0,934 del cociente de la norma, con sensibilidad 0,82 y especificidad 0,91 (exploratorio, 768 pares).
- La abertura de losa no cambia el AUC (0,570 con y sin abertura en el conjunto completo).
- **Esto es una hipótesis, no un resultado:** decir "R_piso sirve en plantas irregulares si los muros paralelos a la carga están en al menos dos líneas" requiere un prerregistro nuevo con edificios nuevos.

**Control:** el modelo irregular reproduce el de HE5b2 en las plantas rectangulares (prueba en `tests/test_teoria_e3.py`). En el subconjunto rectangular, sin abertura, con extremos o núcleo, R_piso da AUC 0,937. El fallo no es del modelo.

## Límites

- Análisis lineal sin torsión accidental.
- Muros de un vano y un solo tipo de L y de abertura.
- Ningún resultado dice que un edificio sea seguro.
