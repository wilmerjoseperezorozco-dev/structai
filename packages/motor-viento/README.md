# motor-viento

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Cargas de viento

Velocidad básica por municipio, Kz, qz, coeficientes de presión de muros y cubierta, factor de ráfaga, fuerzas por nivel y levantamiento de cubierta.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título B.6 |
| Endpoints | 2 (2 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 29 funciones en 3 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/viento/presiones-componentes` | SolicitudPresiones | Dict[str, ResultadoMotor] | Presiones de viento en componentes y revestimientos de edificios bajos (NSR-10 B.6.5) |
| GET | `/viento/salud` | — | SaludViento | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- El endpoint solo expone presiones de componentes y revestimientos de edificios bajos (h ≤ 18 m), lo validado contra FEMA P-55 Ej. 8.7 (validacion/RESULTADOS_FEMA_P55.md, #292).
- La velocidad básica por municipio está SIN VALIDAR (src/v_municipio.py, #320): V entra como dato o como región del mapa.
- El levantamiento de cubierta y los anclajes tienen un solo punto validado y no se exponen (#292).
- Las fuerzas por nivel del sistema principal y el factor de ráfaga no se exponen.

### Cómo correr las pruebas

```bash
cd packages/motor-viento
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
