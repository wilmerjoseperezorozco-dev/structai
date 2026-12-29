# Validación de los métodos numéricos (regla R21)

Corte: 2026-12-23. Issue: https://github.com/wilmerjoseperezorozco-dev/structai/issues/1357.

Un método numérico no se valida comparándolo consigo mismo: dos mallas del mismo cálculo pueden coincidir y estar equivocadas. Aquí se anota contra qué se comparó cada motor, en la magnitud que decide, y con qué error.

## Error medido contra una referencia independiente

| Motor y cálculo | Magnitud que decide | Referencia | Rango | Error | Lado | Prueba |
|---|---|---|---|---|---|---|
| Red de flujo bajo tablestaca | Gradiente de salida; carga en el prisma | Series de modos, sin malla | 560 casos: d/T 0,05–0,95; anchos 0,3T–6T; kx/kz 0,2–30. El motor resuelve 342 y se abstiene en 218 | +2,9 % a +4,2 %; +1,9 % a +4,2 % | Seguro | PR 1429 |
| Taludes de excavación (Bishop) | Factor de seguridad | Taylor con φ = 0; Bishop programado aparte con búsqueda global | 45° a 90° | Era optimista; corregido | Ver abajo | PR 1431 |
| Consolidación de dos capas | Grado de consolidación | Serie de autofunciones, sin nodos ni pasos de tiempo | cv hasta 87 veces distinto, mv hasta 10 veces | Con 4, 20 y 50 celdas por capa: −5,6, −1,6 y −0,5 puntos. La API usa 40 | Predice más lento de lo real | `motor-geotecnia/tests/test_multicapa_exacta.py` |
| Cv por logaritmo del tiempo | Cv | Curva teórica de Terzaghi | Suelos lentos, con la primaria sin terminar | Daba hasta 3,7 veces el real | Ahora se abstiene | PR 1432 |
| Pantalla de muro | Resistencia entre las secciones de diseño | 90 secciones por muro | 538 muros aprobados (el CI repite 200 intentos) | Ninguna sección excedida | Seguro | `motor-concreto/tests/test_pantalla_entre_secciones.py` |
| Contrafuerte de muro | Presión de diseño de cada franja | Presión en 200 alturas | 400 muros con sismo | La real nunca supera la de su franja | Seguro | misma prueba |
| Curva de interacción de columna | φMn para una carga dada | Raíz exacta de φPn(c) = Pu | 200 secciones × 25 cargas | A lo sumo +0,05 % por encima | Prácticamente nulo | `motor-concreto/tests/test_curva_exacta.py` |
| Golpe de ariete con fricción | Carga máxima en la válvula | Malla escalonada con Runge–Kutta 4, sin características | Pérdida por fricción de 0,03 a 18 veces la sobrepresión de Joukowsky; cierre rápido y lento | Con 50 tramos quedaba hasta 7 % corto y con 10 se rompía; ahora menos de 0,3 % de la subida | Era inseguro; corregido | `motor-redes/tests/test_ariete_friccion_1357.py` |
| Espectro, edificio y elastoplástico en el tiempo | Desplazamiento y cortante máximos | El mismo registro con 40 veces más puntos | Registros a 0,005, 0,01 y 0,02 s; T desde 1 muestra por periodo | El espectro perdía hasta 15 % del pico (0,02 s, T = 0,05 s); ahora menos de 0,1 %; edificio, menos de 0,3 % | Era inseguro; corregido | `motor-dinamica/tests/test_paso_de_tiempo_1357.py` |
| Integración paso a paso (Newmark, diferencia central) | Desplazamiento | Vibración libre amortiguada, solución cerrada | Tn/20, Tn/40 y Tn/80, tres ciclos | Aceleración promedio: 9,9, 2,5 y 0,6 %; las otras dos: 5, 1,3 y 0,3 % | El motor informa ese mismo error en la respuesta | misma prueba |
| P-Delta, factor 1/(1 − Q) de A.6.2 | Deriva y momento | Ecuación diferencial de la columna con carga axial, vigas rígidas | Q de 0,10 a 0,30 | En Q = 0,30: deriva −8,8 %, momento −2,8 %. En Q = 0,10 la norma no amplifica: la deriva real es 13,7 % mayor y el momento 11,4 % | Inseguro, propio del método de la norma | `motor-analisis/tests/test_p_delta_exacto_1357.py` |
| Redes a presión | Carga y caudal | EPANET 2.2 | Dos redes, estado permanente | Carga: 0,0082 ft; caudal: 0,003 % | — | `docs/VALIDACION_REDES_EPANET_2026-11.md` |

«Predice más lento» es conservador si se pregunta cuánto esperar para que el asentamiento ocurra, pero no si se pregunta cuánto se habrá asentado ya en una fecha. La diferencia con 40 celdas es menor que 2 puntos en el rango medido.

P-Delta: el motor aplica la norma tal como está escrita. La diferencia sale de la curvatura de cada columna (efecto P-δ), que Q no incluye. Con vigas flexibles pesa menos. Por encima de Q = 0,30 el motor no da factor; la carga crítica exacta de ese entrepiso está en Q = 0,82.

### Las siete familias de `motor-numerico`

Un caso por familia, con tres divisiones cada vez más finas. Error medido en todo el dominio de entrada, no solo en el ejemplo
(`motor-numerico/tests/test_motor_numerico.py`).

| Familia | Caso | Referencia ajena al método | Tolerancia de la API |
|---|---|---|---|
| Elementos finitos | Placa apoyada, con o sin suelo elástico | Serie de Navier | 1,5 % en flecha |
| Volúmenes finitos | Rotura de presa | Ritter (1892) y Stoker (1957) | 2 % en lámina media; el frente seco queda corto y se avisa |
| Diferencias finitas | Consolidación | Serie de Terzaghi | 1 %; con r > 0,5 se declara inestable |
| Elementos discretos | Roca en una ladera | Dinámica del sólido rígido | 0,5 % en velocidad |
| Elementos de contorno | Pila elíptica | Flujo potencial exacto | 1 % en velocidad máxima |
| Sin malla (SPH) | Rotura de presa | Las mismas de volúmenes finitos | 2 % en lámina media; igual aviso del frente |
| Lattice Boltzmann | Cilindros en malla cuadrada | Drummond y Tahir (1984) | 5 % en permeabilidad |

### Taludes: factor de seguridad antes y después de la corrección

| Altura y ángulo | Antes | Ahora |
|---|---|---|
| 12 m, 90° | 2,646 | 1,062 |
| 6 m, 90° | 1,076 | 0,850 |
| 6 m, 75° | 1,414 | 1,282 |
| 6 m, 60° | 1,081 | 1,043 |
| 6 m, 45° | 1,322 | 1,317 |

## Con referencia cerrada o publicada en sus pruebas, sin barrido del error

Se leyó contra qué comparan sus pruebas; no se volvió a medir el error en los extremos del dominio.

| Motor | Contra qué se compara |
|---|---|
| `motor-analisis`, modal y espectral | Frecuencias cerradas de edificios de cortante de uno y dos pisos |
| `motor-analisis`, métodos clásicos y de energía | Soluciones cerradas de vigas, armaduras y pórticos |
| `motor-deformacion`, elementos finitos | Fórmulas cerradas, integración independiente, viga sobre Winkler exacta y cargas de Euler |
| `motor-topologia`, SIMP | Viga MBB publicada (Andreassen et al., 2011), error de 1 % o menos |
| `motor-columnas` | Cálculo a mano y un caso publicado de madera; acero y compuestas sin caso publicado |
| `motor-pilotes` | Cálculo a mano e integración independiente del fuste |

## Losa con aberturas y columnas (`motor-concreto`, `losa_placa`)

Placa delgada por elementos finitos, C.13.4.1 de la NSR-10. Las pruebas están en `test_losa_aberturas.py`.

| Caso | Contra qué se compara | Diferencia aceptada |
|---|---|---|
| Cuatro, tres y dos bordes apoyados | Coeficientes de Timoshenko | 0,5 % en flecha; 2,5 % en momento |
| Placa sobre columnas, paño interior | Coeficiente de Timoshenko | 3 % en flecha |
| Hueco central de 0,2 y 0,4 del lado | Otro elemento, el triángulo de Morley, con dos mallas y extrapolación | 2 % en flecha |
| Corte completo de una losa sobre nueve columnas | Equilibrio de carga y reacciones | 2 % en momento |

Los momentos junto a una esquina de abertura crecen sin límite al refinar la malla. Por eso se promedian en 1 m, un criterio de
StructAI que no viene de la norma. Falta comparar el acero resultante con un ejemplo de diseño publicado.

## Lo que falta

- Golpe de ariete con fricción: comparado con otro método; falta un caso medido o publicado.
- P-Delta: medido en un entrepiso con vigas rígidas. Falta un pórtico completo con vigas flexibles.
- `motor-taludes` no está en `master`; su validación está en pausa.
