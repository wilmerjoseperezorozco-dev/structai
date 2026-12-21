# motor-resistencia

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Resistencia de materiales (axial, torsión, flexión, esfuerzos y falla)

Segundo eslabón de la mecánica (#1239): barras escalonadas con temperatura, hiperestáticas por compatibilidad y holgura; torsión de ejes circulares, rectangulares macizos (St. Venant en serie) y pared delgada (Bredt y abierta); flexión biaxial con axial, cortante VQ/Ib, flujo de cortante y sección transformada; transformación de esfuerzos, Mohr, principales 3D y criterios de falla fijados por el tipo de material; recipientes de pared delgada; propiedades de una curva σ–ε; carga combinada en un punto; pandeo con K teórico, recomendado (AISC C-A-7.1), del nomograma o K = 1 de la NSR-10, resistencia nominal y de diseño del acero (F.2.5.3) y límites de esbeltez del concreto (C.10.10.1) y ejes torsionales hiperestáticos. Cada respuesta trae su chequeo y los pasos.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Mecánica de sólidos elástica lineal: σ = N/A, δ = NL/EA + αΔTL, τ = Tr/J, Bredt, Navier, VQ/Ib, Mohr, Tresca, von Mises, Rankine, Coulomb-Mohr, pr/t; NSR-10 F.2.3.2, F.2.5.1–F.2.5.3, F.2.21.2.3, C.10.10.1, C.10.10.6.3, C.10.10.7.2; Comentario AISC 360 Tabla C-A-7.1 y ecuaciones del nomograma |
| Endpoints | 9 (9 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 46 funciones en 3 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/resistencia/axial` | SolicitudAxial | ResultadoAxial | Barras escalonadas con carga axial y temperatura, empotradas en uno o dos extremos (compatibilidad y holgura) |
| POST | `/resistencia/combinada` | SolicitudCombinada | ResultadoCombinada | Carga combinada en un punto (axial, flexión biaxial, torsión y cortante): estado de esfuerzo y criterio de falla |
| POST | `/resistencia/eje` | SolicitudEje | ResultadoEje | Ejes circulares en torsión por tramos, empotrados en uno o dos extremos (hiperestáticos por compatibilidad) |
| POST | `/resistencia/esfuerzos` | SolicitudEsfuerzos | ResultadoEsfuerzos | Transformación de esfuerzos, círculo de Mohr, principales 3D y criterios de falla según el tipo de material |
| POST | `/resistencia/flexion` | SolicitudFlexionSeccion | ResultadoFlexionSeccion | Esfuerzos por flexión biaxial y axial, cortante VQ/Ib y flujo de cortante en secciones de rectángulos, con sección transformada |
| POST | `/resistencia/material` | SolicitudMaterial | ResultadoMaterial | Propiedades de una curva σ–ε de ensayo: E, fluencia al 0,2 %, fu, ductilidad, resiliencia y tenacidad |
| POST | `/resistencia/pandeo` | SolicitudPandeo | ResultadoPandeo | Pandeo de columnas: K por apoyos, esbeltez, Euler o Johnson, factor de seguridad y viga-columna |
| POST | `/resistencia/recipiente` | SolicitudRecipiente | ResultadoRecipiente | Esfuerzos en recipientes cilíndricos y esféricos de pared delgada a presión interna |
| POST | `/resistencia/torsion` | SolicitudTorsion | ResultadoTorsion | Torsión de ejes circulares macizos o huecos y de secciones de pared delgada cerradas (Bredt) o abiertas |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Elástico lineal y prismático: se abstiene sobre fluencia declarada, con pared gruesa (t/r > 0,1) o pared delgada abierta con L/t < 10.
- Cortante VQ/Ib solo con Ixy = 0; K recomendado de AISC como referencia (no está en la NSR-10); el concreto solo verifica si se puede ignorar la esbeltez (la magnificación queda en el diseño).

### Cómo correr las pruebas

```bash
cd packages/motor-resistencia
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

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
Cubre las fases F1–F3: carga axial, torsión, flexión y cortante, estados de esfuerzo, criterios de falla,
recipientes de pared delgada, curva σ–ε, carga combinada en un punto, pandeo (reutiliza la teoría de columnas de
`motor-deformacion`) y ejes torsionales hiperestáticos.

Pruebas: `python -m pytest -q packages/motor-resistencia/tests`.
