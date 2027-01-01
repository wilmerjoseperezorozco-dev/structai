# dag-proyecto

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Grafo del proyecto

Cada motor es un nodo que produce un artefacto versionado con hash; un cambio aguas arriba invalida lo que depende de él.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | No aplica (infraestructura de trazabilidad) |
| Endpoints | 2 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 79 funciones en 13 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/proyecto/estructural` | SolicitudProyectoEstructural | sin esquema | Diseño integral → análisis → zapata con artefactos versionados |
| GET | `/proyecto/salud` | — | sin esquema | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- El DAG todavía no está conectado a todos los motores (docs/REGISTRO_MOTORES.md).
- Con cargas_piso: la misma carga en todos los niveles, sin voladizos ni reducción de carga viva; luces con cargas distintas se rechazan. Zapata sin sismo.

### Cómo correr las pruebas

```bash
cd packages/dag-proyecto
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
