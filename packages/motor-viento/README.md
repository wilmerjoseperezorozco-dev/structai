# motor-viento

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Cargas de viento

Velocidad básica por municipio, Kz, qz, coeficientes de presión de muros y cubierta, factor de ráfaga, fuerzas por nivel y levantamiento de cubierta.

| Ficha | |
|---|---|
| Estado | **sin endpoint** |
| Normas y métodos | NSR-10 Título B.6 |
| Endpoints | 0 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | no |
| Pruebas del paquete | 18 funciones en 2 archivos |
| En el CI (job `test-motores`) | no |
| Despliegue en Cloud Run | sin atestar |

### Límites conocidos

- Sin endpoint.
- Los anclajes no están validados; la validación existente es contra ejemplos FEMA P-55 (validacion/RESULTADOS_FEMA_P55.md).

### Cómo correr las pruebas

```bash
cd packages/motor-viento
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
