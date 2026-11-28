# motor-concreto

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Concreto reforzado y excavación

Verificación determinista de elementos de concreto reforzado (vigas, zapatas) y de taludes de excavación, usada también por el diseño inverso.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título C; NSR-10 Título H |
| Endpoints | 3 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 287 funciones en 31 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en Cloud Run | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/concreto/salud` | — | sin esquema | Salud |
| POST | `/concreto/talud` | SolicitudTalud | sin esquema | Estabilidad de talud de excavación por Bishop (NSR-10 H.2.4) |
| POST | `/concreto/zapata` | SolicitudZapata | sin esquema | Diseño de zapata aislada (NSR-10 C.11, C.15, H.4) |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Ninguno documentado todavía en `docs/motores.json`. Que no haya límites escritos no significa que no existan.

### Cómo correr las pruebas

```bash
cd packages/motor-concreto
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
