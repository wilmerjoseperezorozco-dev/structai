# motor-licuacion

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Potencial de licuación

Factor de seguridad contra licuación e índice de potencial (LPI) a partir de ensayos SPT.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título H; Procedimiento simplificado NCEER con SPT; LPI de Iwasaki |
| Endpoints | 2 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 74 funciones en 5 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | pendiente de re-verificar (ver `docs/registro_motores.json`) |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/licuacion/salud` | — | sin esquema | Salud |
| POST | `/licuacion/spt` | SolicitudLicuacionSPT | sin esquema | Licuación por SPT: CSR, CRR, FS por estrato y LPI |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Ninguno documentado todavía en `docs/motores.json`. Que no haya límites escritos no significa que no existan.

### Cómo correr las pruebas

```bash
cd packages/motor-licuacion
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
