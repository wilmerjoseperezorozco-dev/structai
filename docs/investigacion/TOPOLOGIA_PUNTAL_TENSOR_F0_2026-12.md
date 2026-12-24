# F0 · Optimización topológica → modelo puntal-tensor (#1195)

Estado del arte y decisiones de diseño. **Sin código.** Fecha: 2026-12-16.

## 1. El problema que resuelve

`motor-concreto` hoy se abstiene en las **regiones-D**:
- `diseno_viga.py` no diseña vigas de gran altura, es decir, con ℓn ≤ 4h según C.10.7.1(a) (#505);
- `contrato_elementos.py` remite al Apéndice C-A.

La NSR-10 permite diseñar esas regiones con un modelo puntal-tensor (C.8.3.2 y Apéndice C-A). La parte difícil es la **geometría** de la cercha, y hoy depende solo del criterio del ingeniero.

La optimización topológica (OT) **propone** el camino de las cargas, el Apéndice C-A **verifica** la cercha y el **ingeniero decide**. Es el patrón RVI (#578): un generador, un verificador simbólico y la persona en el lazo.

## 2. Lo que exige la norma

Numerales leídos en el PDF oficial (`dev/descargas/nsr10`). La extracción de texto pierde los símbolos griegos; se reconstruyen por el contexto.

| Numeral | Requisito | Uso en el motor |
|---|---|---|
| C-A.1 | Región-D: parte del elemento a una distancia *h* de una discontinuidad de fuerza o de geometría | Delimita el dominio a optimizar |
| C-A.2.1 | La cercha debe transferir **todas** las cargas mayoradas a los apoyos o a las regiones-B | Verificación de conectividad carga–apoyo |
| C-A.2.2 | Equilibrio con las cargas aplicadas y las reacciones | Verificación obligatoria |
| C-A.2.3 | La geometría considera las dimensiones de puntales, tensores y zonas nodales | El ancho no es 0: hay que verificar la compatibilidad geométrica |
| C-A.2.4 | Los tensores pueden cruzar puntales; los puntales se cruzan solo en nodos | Verificación topológica del grafo |
| C-A.2.5 | Ángulo puntal–tensor en un nodo **≥ 25°** | Verificación obligatoria; si no se cumple, abstención |
| C-A.2.6 | φFn ≥ Fu, con φ de C.9.3.2.6 | — |
| C.9.3.2.6 | **φ = 0,75** para puntales, tensores, zonas nodales y áreas de apoyo | — |
| C-A.3.1–3.2 | Fns = fce·Acs; fce = 0,85·βs·f′c | — |
| C-A.3.2.1–3.2.4 | βs = 1,0 (prismático); 0,75 o 0,60 (botella, con o sin refuerzo C-A.3.3); 0,40 (elementos en tracción); 0,60 (demás casos) | La OT no sabe si un puntal es botella: **lo declara el ingeniero o se toma el valor conservador** |
| C-A.3.3.1 | Refuerzo transversal Σ(Asi·sen αi)/(bs·si) ≥ 0,003 si f′c ≤ 40 MPa | Condición para usar βs = 0,75 |
| C-A.4.1 | Fnt = Ats·fy (+ preesfuerzo) | — |
| C-A.4.2 | El eje del refuerzo coincide con el eje del tensor | La OT propone el eje; el ingeniero lo ajusta a lo que se puede construir |
| C-A.4.3 | Anclaje del tensor en la zona nodal extendida | Abstención en F2 si no se verifica (va a F3+) |
| C-A.5.1–5.2 | Fnn = fce·Anz; fce = 0,85·βn·f′c; βn = 1,0 (C-C-C), 0,80 (un tensor), 0,60 (dos o más tensores) | El tipo de nodo sale del signo de las barras que llegan |

Dos consecuencias de diseño:
- La norma **no exige** que la cercha sea «óptima». Exige equilibrio, el ángulo mínimo y la resistencia, así que **la OT es un medio, no un requisito**.
- Por eso la salida del motor es «cercha propuesta que cumple C-A» o abstención, **nunca** «diseño óptimo».

## 3. Estado del arte verificado

Toda referencia de esta tabla se comprobó en su fuente: el PDF o la ficha de la editorial o del repositorio. Una corrección ya hecha: el issue #1195 citaba a Liang et al. (2000) en el *ACI Structural Journal*, pero las fuentes la dan en el **ACI Materials Journal**.

| Referencia | Qué aporta | Cómo se verificó |
|---|---|---|
| Bendsøe, M. P. y Sigmund, O. (2003). *Topology Optimization: Theory, Methods, and Applications*. Springer. ISBN 3-540-42992-1. DOI 10.1007/978-3-662-05086-6 | Texto de referencia de SIMP | Fichas de Springer y WorldCat |
| Andreassen, E., Clausen, A., Schevenels, M., Lazarov, B. S. y Sigmund, O. (2011). Efficient topology optimization in MATLAB using 88 lines of code. *Struct. Multidisc. Optim.* 43, 1–16. DOI 10.1007/s00158-010-0594-7 | Algoritmo de base y **benchmark de validación de la F1** (§4) | Preprint leído completo (repositorio KU Leuven) |
| Liang, Q. Q., Xie, Y. M. y Steven, G. P. (2000). Topology optimization of strut-and-tie models in reinforced concrete structures using an evolutionary procedure. *ACI Materials Journal* 97, 322–332 | Primera aplicación de OT (ESO) a puntal-tensor | Solo por citas secundarias y ResearchGate; **texto no leído** |
| Xia, Y., Langelaar, M. y Hendriks, M. A. N. (2020). A critical evaluation of topology optimization results for strut-and-tie modeling of reinforced concrete. *Computer-Aided Civil and Infrastructure Engineering* 35(8), 850–869. DOI 10.1111/mice.12537 (acceso abierto, CC BY 4.0) | Método para pasar de densidades a cercha y **tres medidas de evaluación** (§5) | PDF leído completo (repositorio TU Delft) |
| *Human-Informed Topology Optimization: interactive application of feature size controls*. *Struct. Multidisc. Optim.* (2023). DOI 10.1007/s00158-023-03512-0 | OT con decisiones humanas durante la optimización (HiTop) | Ficha de Springer y DSpace MIT; **autores y texto por leer antes de citar** |
| Williams, C., Deschenes, D. y Bayrak, O. (2011, rev. 2012). *Strut-and-Tie Model Design Examples for Bridges*. CTR 5-5253-01-1 (TxDOT/FHWA) | Ejemplos resueltos gratuitos, candidatos para la F4 | Ficha de CTR UT Austin; **PDF no abierto aún** |
| FHWA-NHI-17-071 (2017). *Strut-and-Tie Modeling (STM) for Concrete Structures, Design Examples*. Ejemplo 1: viga de gran altura simplemente apoyada | Candidato para la F4 | Ficha de ROSA P; el servidor de la FHWA no respondió; **PDF no abierto aún** |

Quedan por leer antes de citarlas: Liang et al. (2000), la de HiTop (2023) y los dos manuales de ejemplos. El reporte de la F4 no puede apoyarse en ellas hasta leerlas.

## 4. Decisión: SIMP con filtro, reimplementado en numpy/scipy

**Por qué SIMP y no ESO, level-set o modelos de material más complejos.** Xia et al. (2020) evaluaron 28 resultados de tres problemas. Concluyen que no ven una mejora clara de los métodos de OT no estándar ni de los modelos de material sofisticados frente a los enfoques convencionales. Además, el material ortótropo con tracción más rígida dio peores modelos puntal-tensor. Lo simple y validado gana.

**Por qué reimplementar.** El código de 88 líneas es de MATLAB, y el DTU lo declara pensado para la enseñanza. StructAI reimplementa **desde las ecuaciones del artículo**, sin copiar el código, en numpy/scipy.sparse, que ya son dependencias: no se agrega ninguna librería.

**Formulación**, según §2 y el apéndice de Andreassen et al.:
- **Rigidez:** SIMP modificado, Ee = Emin + xe^p·(E0 − Emin), con E0 = 1, Emin = 1e-9, ν = 0,3 y p = 3.
- **Objetivo:** minimizar el cumplimiento c = Uᵀ·K·U con volumen ≤ f·N.
- **Actualización:** optimality criteria con límite de movimiento m = 0,2 y η = 1/2; λ por bisección hasta que (l2 − l1)/(l1 + l2) < 1e-3.
- **Parada:** norma L∞ del cambio de las variables < 0,01.
- **Malla:** elementos Q4 cuadrados en esfuerzo plano.
- **Filtros:** de sensibilidad (`ft = 1`) y de densidad (`ft = 2`) con radio rmin.

### Benchmark de la F1 (preregistrado aquí)

Media viga MBB:
- 60×20 elementos, f = 0,5, p = 3, rmin = 2,4;
- carga unitaria hacia abajo en el nodo superior izquierdo;
- simetría en el borde izquierdo (u_x = 0) y apoyo vertical en la esquina inferior derecha.

Andreassen et al. (2011), Fig. 3, reportan:

| Malla | Filtro de sensibilidad | Filtro de densidad |
|---|---|---|
| 60×20 | c = 216,81 | c = 233,71 |
| 150×50 | c = 219,52 | c = 235,73 |
| 300×100 | c = 222,29 | c = 238,31 |

**Criterio de la F1:** reproducir c en 60×20 y 150×50 con error relativo ≤ 1 % para los dos filtros, y obtener la misma topología a simple vista frente a la Fig. 3. El 1 % cubre diferencias de redondeo en la bisección y en el orden de las operaciones. Un desvío mayor indica una formulación distinta y no se ajusta a mano.

**Inconsistencia del artículo, declarada:** el texto dice que rmin = 0,04 × ancho, «i.e. 2,4, 6 y 16». Pero 0,04 × 300 = 12, no 16; el preprint y la versión del repositorio dicen lo mismo. La malla 300×100 queda **fuera** del criterio hasta aclararlo: se reporta con rmin = 12 y con rmin = 16, sin elegir el que mejor coincida.

## 5. De densidades a cercha (diseño de la F2)

Se sigue el procedimiento de Xia et al. (2020, §2), adaptado:
1. **Binarizar** las densidades con un umbral declarado (0,5) y reportar la sensibilidad a ese umbral.
2. **Adelgazar** el dibujo hasta un esqueleto de un píxel con el algoritmo de Zhang y Suen (1984), el que usan Xia et al. Es corto y se implementa sin dependencias.
3. **Detectar nodos** (extremos y bifurcaciones del esqueleto), unir las barras y fusionar nodos a menos de una tolerancia.
4. **Analizar la cercha** articulada con las cargas y los apoyos reales. Si es un mecanismo o queda hiperestática sin solución única, el motor **se abstiene** o se lo propone al ingeniero (F3).
5. **Clasificar** cada barra como puntal o tensor por el signo de su fuerza axial, y cada nodo como C-C-C, C-C-T o C-T-T.
6. **Verificar C-A:**
   - equilibrio (C-A.2.2) y transferencia a los apoyos (C-A.2.1);
   - ángulo ≥ 25° (C-A.2.5);
   - φFn ≥ Fu en puntales, tensores y nodos (C-A.3 a C-A.5), con φ = 0,75.

Métricas de calidad, adoptadas de Xia et al.:
- **STS** (*Suitable Truss Structure*): qué tanto la cercha extraída es analizable y forma un sistema en equilibrio de fuerzas axiales.
- **TRS** (*Tensile Region Similarity*): si los tensores caen donde el dominio lleno tiene tracción.
- **SR** (*Steel Reinforcement*): acero que requiere la cercha, como indicador de economía.

Las tres se reportan y **no** reemplazan la verificación C-A. Una cercha con buen STS que viola los 25° no se entrega.

Limitación que el propio Xia et al. reconoce: la dificultad principal es identificar una cercha usable a partir del continuo. Por eso la F3, con el ingeniero en el lazo, no es un adorno.

## 6. Ingeniero en el lazo (diseño de la F3)

El antecedente es HiTop (2023): en ese marco, las decisiones de diseño las toman humanos y máquinas en colaboración. StructAI se diferencia en que **cada edición del ingeniero se re-verifica contra la NSR-10**, no solo contra el cumplimiento elástico.

Operaciones mínimas:
- mover un nodo;
- borrar o agregar una barra;
- fijar el eje de un tensor a una posición constructiva (recubrimiento y capas de barras, C-A.4.2);
- declarar un puntal como botella con o sin refuerzo (βs);
- volver a correr la OT con una región congelada.

Se mide el tiempo de recálculo de cada operación; la F3 no se promete «en tiempo real» sin esa medición. Cada edición queda registrada. Ese registro es el dato más valioso del proyecto: muestra dónde la OT falla según un ingeniero.

## 7. Alcance, abstenciones y lo que NO se afirma

- Solo 2D en esfuerzo plano, elástico lineal, con espesor constante y una sola condición de carga en F1–F2. Las cargas múltiples van después.
- Dominios: vigas de gran altura (C.10.7), ménsulas con a/d < 2 cuando C.11.8.1 lo permite, encepados en planta 2D y aberturas en vigas.
- Sin no linealidad, sin fisuración y sin 3D. Xia et al. sugieren MEF no lineal para el desempeño real; queda fuera.
- Estado **CANDIDATA**, apagado en la API hasta la F4.
- No se dice «optimización topológica en tiempo real» en la web ni en el README hasta que la F3 esté medida (#1196).

## 8. Próximos pasos

| Fase | Entregable | Criterio |
|---|---|---|
| F1 | Paquete `motor-topologia` (o módulo en motor-concreto, por decidir) con SIMP 2D y pruebas | §4: c dentro del 1 % en 60×20 y 150×50 |
| F2 | Extracción de cercha + verificación C-A + STS/TRS/SR | Toda cercha entregada cumple C-A.2.2 y C-A.2.5; las inválidas terminan en abstención |
| F3 | API de edición y re-verificación | Tiempo de recálculo medido |
| F4 | Hipótesis preregistrada contra los ejemplos publicados de §3, una vez leídos | Se publica pase o no pase |

Pregunta abierta para Wilmer: ¿el módulo vive dentro de `motor-concreto`, al lado de `diseno_viga.py`, donde está la abstención, o en un paquete propio `motor-topologia`, reutilizable para acero y madera?
