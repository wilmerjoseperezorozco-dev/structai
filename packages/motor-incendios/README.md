# motor-incendios

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Protección contra incendios

Red de rociadores y gabinetes: hidráulica Hazen-Williams, verificación de bomba y NPSH, tanque, optimización de diámetros y geometría desde los pórticos.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Títulos J y K; Parámetros NFPA (solo valores numéricos) |
| Endpoints | 1 (1 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 124 funciones en 11 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/incendios/hidraulica` | SolicitudHidraulicaApi | ResultadoHidraulica | Hidráulica de una red de rociadores en árbol (solo hidráulica: sin resistencia al fuego ni Títulos J/K) |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Solo la hidráulica tiene endpoint, con alcance tipado: no incluye la verificación de resistencia al fuego ni la de los Títulos J y K hasta que el responsable del proyecto cierre las 6 celdas pendientes de la fase F0 (#336).
- Los precios reales no viajan con el repositorio.

### Cómo correr las pruebas

```bash
cd packages/motor-incendios
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
