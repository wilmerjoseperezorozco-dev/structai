# motor-redes

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Redes hidráulicas

Redes a presión en régimen permanente y periodo extendido, con bombas y válvulas, y golpe de ariete.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Resolución 0330 de 2017 |
| Endpoints | 4 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 105 funciones en 10 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | pendiente de re-verificar (ver `docs/registro_motores.json`) |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/redes/ariete` | SolicitudAriete | sin esquema | Golpe de ariete por el método de las características (tubería simple, cierre de válvula) |
| POST | `/redes/periodo` | SolicitudPeriodo | sin esquema | Periodo extendido con tanques de nivel variable y patrón de demanda |
| POST | `/redes/permanente` | SolicitudRed | sin esquema | Red mallada en estado permanente: cargas, caudales, presiones y velocidades |
| GET | `/redes/salud` | — | sin esquema | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Ninguno documentado todavía en `docs/motores.json`. Que no haya límites escritos no significa que no existan.

### Cómo correr las pruebas

```bash
cd packages/motor-redes
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
