# motor-vulnerabilidad-vivienda

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Vulnerabilidad de vivienda

Evaluación de vulnerabilidad sísmica de vivienda de mampostería de 1 y 2 pisos con un checklist ponderado de 15 criterios.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título E; AIS (2004), manual de evaluación de vivienda |
| Endpoints | 3 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 18 funciones en 1 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| GET | `/vulnerabilidad-vivienda/checklist` | — | sin esquema | Los 15 criterios del checklist AIS, con sus 3 descripciones cada uno |
| POST | `/vulnerabilidad-vivienda/evaluar` | EvaluacionVulnerabilidadRequest | sin esquema | Calcula la vulnerabilidad sísmica ponderada a partir de las 15 respuestas del checklist |
| GET | `/vulnerabilidad-vivienda/salud` | — | sin esquema | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Versión 0 determinística, sin aprendizaje automático; no es una adaptación de FEMA P-154 (#51).

### Cómo correr las pruebas

```bash
cd packages/motor-vulnerabilidad-vivienda
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
