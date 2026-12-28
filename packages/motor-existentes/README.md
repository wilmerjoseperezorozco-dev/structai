# motor-existentes

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Edificaciones existentes (NSR-10 A.10)

Índices de sobreesfuerzo y de flexibilidad de una edificación construida antes de la NSR-10: resistencia efectiva con φc·φe, R′ según la información disponible, E = Fs/R′ y límites según el uso y la época de A.10.9.2 (#549 F1).

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Capítulo A.10 (A.10.2.2, A.10.4, A.10.9.2) |
| Endpoints | 1 (1 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 17 funciones en 1 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/existentes/evaluacion` | SolicitudEvaluacionExistente | ResultadoEvaluacionExistente | Índices de sobreesfuerzo y flexibilidad de una edificación existente (NSR-10 A.10.4 y A.10.9.2) |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Calidad, estado, resistencias existentes y demandas los declara el ingeniero; el Ae de seguridad limitada (Apéndice A-4) no está cargado.
- No dice que una edificación sea segura o habitable; sin caso publicado de validación todavía (HIPÓTESIS); no cubre ampliaciones (A.10.7, A.10.8) ni reparación posterior a sismo (A.10.10).

### Cómo correr las pruebas

```bash
cd packages/motor-existentes
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Evaluación de edificaciones construidas antes de la NSR-10, según el Capítulo A.10 (#549, F1).

- **Entradas declaradas por el ingeniero:** calidad y estado (A.10.2.2), información sobre el diseño original y R de A.3, resistencias existentes y demandas de su análisis.
- **Lo que aplica el motor:** φc·φe (Tabla A.10.4-1), R′ (A.10.4.2.4), E = Fs/R′ (A.10.4.2.8), los índices de sobreesfuerzo y de flexibilidad (A.10.4.3) y los límites según uso y época (A.10.9.2).
- **Salida:** índices y si están dentro del límite. **Nunca** dice que una edificación sea segura o habitable.

Endpoint: `POST /existentes/evaluacion`. Lectura de la norma y pendientes en `docs/investigacion/EXISTENTES_A10_F0_2026-12.md`.
