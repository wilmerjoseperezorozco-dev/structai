# motor-resistencia

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->
<!-- ficha-catalogo:fin -->

Primer eslabón de la secuencia de mecánica de la épica de fundamentos (#1237, #1238).

- `POST /estatica/cuerpos-rigidos`: cuerpos rígidos planos (polilíneas) con apoyos (rodillo, articulación,
  empotramiento, biela, cable) y rótulas internas (vigas Gerber, arcos triarticulados, marcos). Clasifica por el rango
  de la matriz de equilibrio; si es isostática entrega reacciones, fuerzas en rótulas y diagramas N/V/M; si es
  hiperestática o un mecanismo, se abstiene con la regla y qué hacer.
- `POST /estatica/armadura`: armaduras planas por el método de los nudos; barras en tracción, compresión o fuerza nula.

Cada respuesta trae el chequeo independiente ΣF, ΣM (#1245) y los pasos (DCL, ecuaciones, solución) para el modo paso a
paso (#1247). Pruebas con solución a mano en `tests/test_motor_estatica.py`.

Segundo eslabón de la secuencia de mecánica de la épica #1237 (issue #1239), después de `motor-estatica`.
Cubre las fases F1 y F2: carga axial, torsión, flexión y cortante, estados de esfuerzo, criterios de falla,
recipientes de pared delgada y la curva σ–ε. La F3 (carga combinada y pandeo con `motor-deformacion`) queda pendiente.

Pruebas: `python -m pytest -q packages/motor-resistencia/tests`.
