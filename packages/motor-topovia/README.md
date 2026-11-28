# motor-topovia

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## TopoVía — topografía vial

Poligonal cerrada, áreas y volúmenes de movimiento de tierra, curva horizontal y replanteo, radio mínimo INVIAS y número estructural de pavimento flexible.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Topografía clásica (poligonales, áreas medias, Brückner); MAGNA-SIRGAS / IGAC; INVIAS; AASHTO-93 |
| Endpoints | 4 (4 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 39 funciones en 2 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en Cloud Run | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/topovia/curva-circular` | SolicitudCurva | Dict[str, ResultadoMotor] | Elementos y replanteo por deflexiones de una curva circular simple |
| POST | `/topovia/poligonal-cerrada` | SolicitudPoligonal | Dict[str, ResultadoMotor] | Cierre y compensación de una poligonal cerrada (Bowditch o Tránsito) |
| GET | `/topovia/salud` | — | SaludTopovia | Salud |
| POST | `/topovia/volumenes` | SolicitudVolumenes | Dict[str, ResultadoMotor] | Volúmenes de corte y relleno por áreas medias y diagrama de masas |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- El endpoint expone solo poligonal cerrada, volúmenes con diagrama de masas y curva circular; el radio mínimo y el SN se piden a /vias (src/contrato_api.py, #357).
- Las tolerancias de cierre por orden (src/models.py) no están cotejadas contra un documento del IGAC (src/contrato_api.py).
- La curva es circular simple, sin espirales de transición, y no verifica radio mínimo ni peralte (src/contrato_api.py).
- El diagrama de masas del endpoint usa un factor de conversión dado por el ingeniero; el de engine.py, con factores por defecto, no se expone (src/contrato_api.py).

### Cómo correr las pruebas

```bash
cd packages/motor-topovia
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
