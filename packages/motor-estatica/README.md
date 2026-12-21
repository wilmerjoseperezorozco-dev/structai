# motor-estatica

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Estática (cuerpos rígidos, armaduras, cables, secciones y fricción)

Primer eslabón de la mecánica (#1238): reacciones de cuerpos rígidos planos unidos por rótulas y de cuerpos rígidos 3D, clasificación isostática/hiperestática/inestable por el rango de la matriz de equilibrio, diagramas N/V/M por secciones, armaduras planas por nudos y por secciones con las barras nulas reconocidas por inspección, armaduras espaciales, cables (concentradas, parábola, catenaria con apoyos a cualquier altura), centroide e inercias de secciones compuestas y fricción seca (deslizar o volcar, banda, cuñas con autobloqueo); cada respuesta trae su chequeo de equilibrio y los pasos.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Estática de cuerpos rígidos (ΣF = 0, ΣM = 0, plano y espacio); método de las secciones y de los nudos (planos y espaciales); teorema general del cable; ejes paralelos; fricción de Coulomb |
| Endpoints | 7 (7 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 52 funciones en 3 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/estatica/armadura` | SolicitudArmadura | ResultadoArmadura | Fuerzas en las barras y reacciones de una armadura plana por el método de los nudos |
| POST | `/estatica/armadura-espacial` | SolicitudArmadura3D | ResultadoArmadura3D | Armadura espacial por el método de los nudos: determinación 3j, reacciones, fuerzas y barras nulas |
| POST | `/estatica/cable` | CableConcentradas \| CableParabolico \| CableCatenaria | ResultadoCable | Cables con cargas concentradas, carga uniforme horizontal (parábola) o peso propio (catenaria): tensión horizontal, tensiones máximas, geometría y longitud |
| POST | `/estatica/cuerpo-3d` | SolicitudCuerpo3D | ResultadoCuerpo3D | Reacciones y determinación de un cuerpo rígido en el espacio (6 ecuaciones de equilibrio) |
| POST | `/estatica/cuerpos-rigidos` | SolicitudCuerpos | ResultadoCuerpos | Reacciones, determinación (isostática, hiperestática, inestable) y diagramas N/V/M de cuerpos rígidos planos unidos por rótulas |
| POST | `/estatica/friccion` | FriccionBloque \| FriccionBanda \| FriccionCuna | ResultadoFriccion | Fricción seca: bloque que desliza o vuelca sobre un plano, y banda sobre tambor |
| POST | `/estatica/seccion` | SolicitudSeccion | ResultadoSeccion | Centroide, inercias centroidales, ejes principales, radios de giro y módulos de una sección compuesta |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Primer orden y cuerpos rígidos, sin material ni deformaciones; las hiperestáticas y los mecanismos se clasifican y se abstiene (hiperestáticas → /analisis).
- Catenaria desnivelada solo con la longitud del cable dada; cuñas con fuerzas concurrentes (sin vuelco del bloque); secciones sin comprobar huecos ni traslapes; armaduras y cables sin verificar resistencia, pandeo ni alargamiento.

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
