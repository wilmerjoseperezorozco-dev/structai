# motor-analisis

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Análisis estructural matricial

Análisis por rigidez directa de pórticos 2D y 3D con diafragma rígido; fuerza horizontal equivalente 3D con torsión, derivas, combinaciones y envolventes.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título A (FHE, derivas); NSR-10 Título B (combinaciones) |
| Endpoints | 2 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 57 funciones en 5 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en Cloud Run | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/analisis/portico` | SolicitudPortico | sin esquema | Pórtico plano por rigidez directa |
| GET | `/analisis/salud` | — | sin esquema | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Ninguno documentado todavía en `docs/motores.json`. Que no haya límites escritos no significa que no existan.

### Cómo correr las pruebas

```bash
cd packages/motor-analisis
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
