# Peso propio de las columnas en el pórtico plano

**Qué pasaba.** El peso de las columnas entraba en la masa sísmica, pero no en el caso de carga muerta (D) de los tres análisis del
pórtico plano: `diseno_portico`, `grilla_vectorizada` y `diseno_por_pisos`. En la cadena `/proyecto/estructural` faltaba además el
peso de las vigas. El edificio 3D ya sumaba los dos.

**Qué se corrigió.** El peso de cada columna entra en D como carga vertical en su cabeza, con la constante de B.3.2. Es exacto en la
base y conservador en el resto de la columna.

**Cuánto cambia.** 90 pórticos de sección uniforme (Pereira DES, Medellín DMO y Barranquilla DMI; 2, 5 y 8 pisos; 2 vanos de 5 m y
3 de 7 m; columnas de 400 a 800 mm; vigas de 350×600 mm; D = 22 y L = 8 kN/m):

| Medida | Resultado |
|---|---|
| Reacción máxima de carga muerta en la base | +5,8 % a +34,1 % (mediana +18,2 %) |
| Pórticos que pasan de cumplir a no cumplir, o al revés | 0 de 90 |
| Costo de las columnas, en los 37 que cumplen | cambia en 1 (+0,5 %) |

El diseño de vigas y columnas casi no cambia. Cambian las reacciones, y con ellas cualquier cimentación dimensionada con ellas: una
zapata calculada con las reacciones anteriores recibió menos carga de la real y hay que recalcularla.

**Por qué no se vio antes.** Dos pruebas de equilibrio comparaban las reacciones con la carga de las vigas, sin las columnas: daban
por buena la omisión. Ahora el equilibrio se compara con el peso completo, calculado a mano.

**Sin repetir.** Los corpus de pórticos planos anteriores a esta corrección no se han vuelto a correr.
