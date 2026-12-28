# Actualizar los precios de 2018 sin tocar la base: prerregistro (2026-12-27)

**Pregunta.** ¿Con qué factor se lleva a 2026 un precio de 2018 del catálogo propio, y con qué rango?

**Candidatos**
- F0: 1,00 (mostrar el precio viejo).
- F1: 1,82 (el factor escrito en el catálogo; su origen se está cuestionando).
- F2: índice total nacional del DANE, ICCV dic-2018 a dic-2021 encadenado con ICOCED dic-2021 a oct-2026.
- F3: el mismo encadenamiento por grupo (materiales, mano de obra, equipo) y por insumo cuando hay serie.
- F4: F3 × c. El nivel c es la mediana del cociente observado / F3, aprendida sin la familia que se evalúa.

**Parejas.** Mismo producto en 2018 y 2026, elegido por la descripción. Están en `parejas.py`.
- Conjunto B, mercado: INVIAS 2026-1, tiendas y criterio de obra. Decide.
- Conjunto A, catálogo de compras del Estado (IAD, ago-2026). Es informativo: su canal cobra más que el mercado y ese exceso se confunde con el alza.

**Medida.** Mediana de |ln(observado / predicho)|, dejando fuera una familia completa cada vez.

**Reglas de decisión**
1. Gana el candidato con menor error en B. Con diferencia menor de 0,02 gana el más simple, en el orden F2, F3, F4, F1.
2. F1 solo se descarta si pierde por 0,02 o más.
3. El rango del 80 % sale de los residuos de B sin la familia evaluada. Se usa si cubre al menos 75 % de B.
4. Si ningún candidato mejora a F0, no se actualiza nada.
5. Pase lo que pase, el valor se muestra como estimación y nunca se escribe en la base.

**Lo que ya se había visto.** Unas 12 parejas de B se compararon hoy a mano (malla, concreto, repisa, puntilla, desencofrante), con cocientes entre 0,6 y 2,7. Los cocientes de A no se han visto. B no es ciego: el resultado es exploratorio y no confirma nada por sí solo.

**Límites.** El mes exacto de los precios de 2018 no consta; se supone diciembre. No consta si llevan IVA; IAD e INVIAS no lo llevan.
