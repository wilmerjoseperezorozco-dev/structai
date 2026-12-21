# orquestador

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Orquestador y diseño inverso

Encadena motores en cascada (análisis, concreto, geotecnia, APU) y busca el diseño que cumple la NSR-10 al menor costo, con frontera de Pareto.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 (vía los motores que encadena) |
| Endpoints | 7 (4 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 294 funciones en 31 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/orquestador/edificio-3d/cimentacion` | SolicitudCimentacionEdificio3D | ResultadoCimentacion3D | Cimentación del edificio 3D: MEDICIÓN de zapatas (no es diseño; no sustituye el diseño geotécnico ni estructural) |
| POST | `/orquestador/edificio-3d/diseno` | SolicitudDisenoEdificio3D | ResultadoDisenoEdificio3D | Edificio de pórticos 3D: sismo, deriva, viento opcional y refuerzo de vigas, columnas y nudos |
| POST | `/orquestador/portico-integral` | SolicitudDisenoIntegral | sin esquema | Diseño integral de pórtico: mínimo costo sobre una rejilla acotada |
| POST | `/orquestador/portico-pareto` | SolicitudParetoPortico | sin esquema | Optimizador de pórtico: frontera de Pareto exacta (costo, acero, concreto, CO₂e, deriva, D/C) |
| POST | `/orquestador/portico-por-pisos` | SolicitudPorPisos | ResultadoPorPisos | Pórtico con secciones por piso (MILP + verificación exacta): solución factible acotada, no óptimo global |
| POST | `/orquestador/portico-punta-a-punta` | SolicitudPuntaAPunta | ResultadoPuntaAPunta | Pórtico de punta a punta: diseño por pisos, equilibrio del pórtico final, cartilla de hierros y despiece |
| GET | `/orquestador/salud` | — | sin esquema | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Ninguno documentado todavía en `docs/motores.json`. Que no haya límites escritos no significa que no existan.

### Cómo correr las pruebas

```bash
cd packages/orquestador
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
