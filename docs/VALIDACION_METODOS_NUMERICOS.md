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
| Redes a presión | Carga y caudal | EPANET 2.2 | Dos redes, estado permanente | Carga: 0,0082 ft; caudal: 0,003 % | — | `docs/VALIDACION_REDES_EPANET_2026-11.md` |

«Predice más lento» es conservador si se pregunta cuánto esperar para que el asentamiento ocurra, pero no si se pregunta cuánto se habrá asentado ya en una fecha. La diferencia con 40 celdas es menor que 2 puntos en el rango medido.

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
| `motor-dinamica`, integración en el tiempo y espectro | Cálculo a mano de un grado de libertad |
| `motor-redes`, golpe de ariete | Joukowsky y onda cuadrada sin fricción, exactas; con fricción solo propiedades físicas |
| `motor-topologia`, SIMP | Viga MBB publicada (Andreassen et al., 2011), error de 1 % o menos |
| `motor-columnas` | Cálculo a mano y un caso publicado de madera; acero y compuestas sin caso publicado |
| `motor-pilotes` | Cálculo a mano e integración independiente del fuste |

## Lo que falta

- P-Delta y segundo orden: barrer cerca de la carga crítica, donde la amplificación decide.
- Golpe de ariete con fricción: falta un caso numérico publicado.
- `motor-dinamica`: medir el error según el tamaño del paso de tiempo.
- `motor-taludes` no está en `master`; su validación está en pausa.
