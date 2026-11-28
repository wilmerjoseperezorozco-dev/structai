# motor-vias

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Diseño vial INVIAS

Diseño geométrico, pavimentos AASHTO-93, mantenimiento, topografía y verificación de materiales según NTC.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | INVIAS 2008; AASHTO-93; NTC de materiales |
| Endpoints | 20 (0 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | no |
| Pruebas del paquete | 74 funciones en 2 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en Cloud Run | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/vias/geometrico` | DisenoGeometricoRequest | sin esquema | Validación de diseño geométrico (Manual INVIAS 2008/2025) |
| POST | `/vias/mantenimiento` | MantenimientoRequest | sin esquema | Diagnóstico y planificación de mantenimiento (Manual INVIAS 2016) |
| POST | `/vias/ntc/121` | NTC121Request | sin esquema | Cemento hidráulico — especificación de desempeño (NTC 121) |
| POST | `/vias/ntc/1299` | NTC1299Request | sin esquema | Aditivos químicos para concreto (NTC 1299 / ASTM C494) |
| POST | `/vias/ntc/1362` | NTC1362Request | sin esquema | Cemento hidráulico blanco (NTC 1362) |
| POST | `/vias/ntc/2017` | NTC2017Request | sin esquema | Adoquines de concreto para pavimentos (NTC 2017) |
| POST | `/vias/ntc/3459` | NTC3459Request | sin esquema | Agua para elaboración de concreto (NTC 3459) |
| POST | `/vias/ntc/3493` | NTC3493Request | sin esquema | Cenizas volantes y puzolanas naturales — aditivo mineral (NTC 3493 / ASTM C618) |
| POST | `/vias/ntc/3502` | NTC3502Request | sin esquema | Aditivos incorporadores de aire (NTC 3502 / ASTM C260) |
| POST | `/vias/ntc/3760` | NTC3760Request | sin esquema | Pigmentos para concreto coloreado (NTC 3760 / ASTM C979) |
| POST | `/vias/ntc/4018` | NTC4018Request | sin esquema | Escoria de alto horno granulada y molida (NTC 4018 / ASTM C989) |
| POST | `/vias/ntc/4024` | NTC4024Request | sin esquema | Prefabricados de concreto — muestreo y ensayo (NTC 4024) |
| POST | `/vias/ntc/4342` | NTC4342Request | sin esquema | Geotextiles — retención asfáltica (NTC 4342) |
| POST | `/vias/ntc/4924/agregado` | NTC4924AgregadoRequest | sin esquema | Agregados livianos para mampostería (NTC 4924 / ASTM C331) |
| POST | `/vias/ntc/4924/mamposteria` | NTC4924MamposteriaRequest | sin esquema | Unidad de mampostería con agregado liviano (NTC 4924) |
| POST | `/vias/ntc/5147` | NTC5147Request | sin esquema | Resistencia a la abrasión — arena y disco metálico (NTC 5147) |
| POST | `/vias/ntc/6008` | NTC6008Request | sin esquema | Terminología y clasificación de adoquines y losetas (NTC 6008) |
| POST | `/vias/pavimentos` | PavimentosRequest | sin esquema | Diseño estructural de pavimentos (AASHTO 93 adaptado) |
| GET | `/vias/salud` | — | sin esquema | Salud |
| POST | `/vias/topografia/cierre` | CierreNivelacionRequest | sin esquema | Tolerancia de cierre en nivelación geométrica (INVIAS/IDU/IGAC) |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- La conversión del pavimento rígido (SN/0,39) y los espesores mínimos por tránsito no están verificados contra el Manual de INVIAS; no usar el costo paramétrico como diseño (#106).

### Cómo correr las pruebas

```bash
cd packages/motor-vias
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
