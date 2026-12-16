# motor-vias

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Diseño vial INVIAS

Diseño geométrico, pavimentos AASHTO-93, mantenimiento, topografía y verificación de materiales según NTC.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | INVIAS 2008; AASHTO-93; NTC de materiales |
| Endpoints | 20 (20 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 100 funciones en 4 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/vias/geometrico` | DisenoGeometricoRequest | DisenoGeometricoResponse | Validación de diseño geométrico (Manual INVIAS 2008/2025) |
| POST | `/vias/mantenimiento` | MantenimientoRequest | MantenimientoResponse | Diagnóstico y planificación de mantenimiento (Manual INVIAS 2016) |
| POST | `/vias/ntc/121` | NTC121Request | NTC121Response | Cemento hidráulico — especificación de desempeño (NTC 121) |
| POST | `/vias/ntc/1299` | NTC1299Request | NTC1299Response | Aditivos químicos para concreto (NTC 1299 / ASTM C494) |
| POST | `/vias/ntc/1362` | NTC1362Request | NTC1362Response | Cemento hidráulico blanco (NTC 1362) |
| POST | `/vias/ntc/2017` | NTC2017Request | NTC2017Response | Adoquines de concreto para pavimentos (NTC 2017) |
| POST | `/vias/ntc/3459` | NTC3459Request | NTC3459Response | Agua para elaboración de concreto (NTC 3459) |
| POST | `/vias/ntc/3493` | NTC3493Request | NTC3493Response | Cenizas volantes y puzolanas naturales — aditivo mineral (NTC 3493 / ASTM C618) |
| POST | `/vias/ntc/3502` | NTC3502Request | NTC3502Response | Aditivos incorporadores de aire (NTC 3502 / ASTM C260) |
| POST | `/vias/ntc/3760` | NTC3760Request | NTC3760Response | Pigmentos para concreto coloreado (NTC 3760 / ASTM C979) |
| POST | `/vias/ntc/4018` | NTC4018Request | NTC4018Response | Escoria de alto horno granulada y molida (NTC 4018 / ASTM C989) |
| POST | `/vias/ntc/4024` | NTC4024Request | NTC4024Response | Prefabricados de concreto — muestreo y ensayo (NTC 4024) |
| POST | `/vias/ntc/4342` | NTC4342Request | NTC4342Response | Geotextiles — retención asfáltica (NTC 4342) |
| POST | `/vias/ntc/4924/agregado` | NTC4924AgregadoRequest | NTC4924Response | Agregados livianos para mampostería (NTC 4924 / ASTM C331) |
| POST | `/vias/ntc/4924/mamposteria` | NTC4924MamposteriaRequest | NTC4924Response | Unidad de mampostería con agregado liviano (NTC 4924) |
| POST | `/vias/ntc/5147` | NTC5147Request | NTC5147Response | Resistencia a la abrasión — arena y disco metálico (NTC 5147) |
| POST | `/vias/ntc/6008` | NTC6008Request | NTC6008Response | Terminología y clasificación de adoquines y losetas (NTC 6008) |
| POST | `/vias/pavimentos` | PavimentosRequest | PavimentoResponse | Diseño estructural de pavimentos (AASHTO 93 adaptado) |
| GET | `/vias/salud` | — | SaludVias | Salud |
| POST | `/vias/topografia/cierre` | CierreNivelacionRequest | CierreNivelacionResponse | Tolerancia de cierre en nivelación geométrica (INVIAS/IDU/IGAC) |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- La losa de concreto usa la ecuación AASHTO-93 de pavimento rígido (exige k y S'c), pero los espesores no se han cotejado con los catálogos INVIAS ni los ha validado un ingeniero de pavimentos; no usar el costo paramétrico como diseño (#106).

### Cómo correr las pruebas

```bash
cd packages/motor-vias
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
