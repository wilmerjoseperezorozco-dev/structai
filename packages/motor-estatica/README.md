# motor-estatica

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Estática (cuerpos rígidos y armaduras)

Primer eslabón de la mecánica (#1238): reacciones de cuerpos rígidos planos unidos por rótulas, clasificación isostática/hiperestática/inestable por el rango de la matriz de equilibrio, diagramas N/V/M por secciones con el extremo exacto de M, y fuerzas en barras de armaduras planas por nudos; cada respuesta trae su chequeo de equilibrio y los pasos.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Estática de cuerpos rígidos (ΣFx = ΣFy = ΣM = 0) y método de las secciones; método de los nudos |
| Endpoints | 2 (2 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 23 funciones en 1 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/estatica/armadura` | SolicitudArmadura | ResultadoArmadura | Fuerzas en las barras y reacciones de una armadura plana por el método de los nudos |
| POST | `/estatica/cuerpos-rigidos` | SolicitudCuerpos | ResultadoCuerpos | Reacciones, determinación (isostática, hiperestática, inestable) y diagramas N/V/M de cuerpos rígidos planos unidos por rótulas |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Solo plano (2D) y primer orden: cuerpos rígidos, sin material ni deformaciones; las hiperestáticas y los mecanismos se clasifican y se abstiene (hiperestáticas → /analisis/portico).
- Sin cables parabólicos ni catenarias, equilibrio 3D, centroides, inercias ni fricción todavía (#1238 F3); las armaduras no verifican resistencia ni pandeo.

### Cómo correr las pruebas

```bash
cd packages/motor-estatica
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
