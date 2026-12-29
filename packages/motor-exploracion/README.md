# motor-exploracion (#273)

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Exploración geotécnica

Pre-diseño del estudio de suelos: categoría de la unidad de construcción, número y profundidad mínima de sondeos, nivel freático esperado y mediciones adicionales recomendadas.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título H.3 |
| Endpoints | 2 (2 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 34 funciones en 3 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/exploracion/pre-diseno` | SolicitudExploracion | Dict[str, ResultadoMotor] | Pre-diseño del estudio geotécnico: categoría, sondeos y profundidad (NSR-10 H.3) |
| GET | `/exploracion/salud` | — | SaludMotor | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- H.3.2.5 puede incluir criterios adicionales de profundidad que no están transcritos en el corpus (src/contrato_api.py).

### Cómo correr las pruebas

```bash
cd packages/motor-exploracion
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Pre-diseño del estudio geotécnico: antes de contratar el estudio de suelos, dice qué explorar y qué medir, con su evidencia.

| Salida | Qué es | Fuente |
|---|---|---|
| `categoria` | Categoría de la unidad de construcción: la más desfavorable entre la de niveles y la de carga | NSR-10 H.3.1.1, Tabla H.3.1-1 |
| `exploracion_minima` | Número mínimo de sondeos y profundidad | Tabla H.3.2-1 y H.3.2.5, con Δσ = 10 % por Boussinesq (`motor-geotecnia`) |
| `nivel_freatico` | Alarma de nivel somero: solo con el punto del lote, en llanura de Hammond y en Casanare, Guainía, Guaviare o Meta. En otro departamento, o sin él, responde `sin_validar` y pide medir (#708) | H2, H2b, H2c y H8 de #273, validados en esos cuatro departamentos |
| `recomendaciones` | Piezómetro, prueba de carga estática, licuación y estabilidad de taludes | H1 y H7 de #273; NSR-10 H.4.7.3, H.10.2.1 y A.2.4 |

**Privacidad:**
- El motor **no recibe coordenadas**. Solo recibe métricas de terreno ya calculadas: relieve a 1 km, pendiente y relieve a 5 km, y eventos de remoción en masa a 5 km.
- Con `ubicacion="municipio"` rechaza esas métricas, porque serían de la cabecera (H8).

**Fuera de lo validado** la salida dice "no aplica" o "sin dato". No hay valores por defecto: una entrada inválida falla.

**Pendiente:**
- Criterios adicionales de H.3.2.5 que no están transcritos en el corpus.
- Socavación (H3).
- Exposición en la API.

```powershell
python -m pytest packages/motor-exploracion/tests -q
```
