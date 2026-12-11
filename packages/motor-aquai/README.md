# motor-aquai

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## AquAI — acueducto y alcantarillado

Proyección de población, caudales, hidráulica (Manning, Hazen-Williams, golpe de ariete, bombeo), hidrología con datos IDEAM, PTAP, PTAR, lagunas, tarifas CRA y verificación normativa.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Resolución 0330 de 2017 (reemplazó al RAS 2000); Metodología tarifaria CRA |
| Endpoints | 19 (19 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 126 funciones en 6 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | pendiente de re-verificar (ver `docs/registro_motores.json`) |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/aquai/caudales` | CaudalesRequest | CaudalesResponse | Dotación y caudales de diseño (Qmd, Qmh, Qci) |
| POST | `/aquai/hidraulica` | HazenWilliamsRequest | HazenWilliamsResponse | Hidráulica de tuberías — Hazen-Williams |
| POST | `/aquai/hidraulica/ariete` | ArieteRequest | ArieteResponse | Golpe de ariete (Joukowski) |
| POST | `/aquai/hidraulica/bombeo` | BombeoRequest | BombeoResponse | Estación de bombeo — TDH, potencia y NPSH |
| POST | `/aquai/hidraulica/manning` | ManningRequest | ManningResponse | Manning — alcantarillado a gravedad |
| POST | `/aquai/hidrologia` | HidrologiaRequest | HidrologiaResponse | Hidrología — caudal de diseño (Método Racional) |
| GET | `/aquai/hidrologia/caudal-ideam` | — | CaudalIdeamResponse | Caudal medio mensual reciente de ríos IDEAM (contexto de riesgo de inundación) |
| POST | `/aquai/hidrologia/caudal-regional` | SolicitudCaudalRegional | CaudalRegional | Caudal máximo de TAMIZAJE en sitios sin aforo (caudal específico regional, #151) |
| GET | `/aquai/hidrologia/estaciones-ideam` | — | EstacionesIdeamResponse | Estaciones IDEAM cercanas al proyecto (dato real de referencia) |
| GET | `/aquai/hidrologia/precipitacion-ideam` | — | PrecipitacionIdeamResponse | Observaciones recientes de precipitación IDEAM (dato real, sin validar) |
| POST | `/aquai/poblacion` | PoblacionRequest | PoblacionResponse | Proyección de población de diseño |
| POST | `/aquai/reporte/memoria` | — | archivo application/pdf | Generar memoria de cálculo en PDF |
| GET | `/aquai/salud` | — | SaludAquAI | Salud |
| POST | `/aquai/saneamiento/lagunas` | SolicitudLagunas | ResultadoLagunas | Sistema lagunar en serie: anaerobia, facultativa y maduración óptimas (Res. 0330) |
| POST | `/aquai/saneamiento/ptap` | PTAPRequest | ResultadoPTAP | Dimensionar PTAP (contrato ResultadoMotor; detalle en `valor`) |
| POST | `/aquai/saneamiento/ptar` | PTARRequest | ResultadoPTAR | Dimensionar PTAR (contrato ResultadoMotor; detalle en `valor`) |
| POST | `/aquai/sui/reporte` | ReporteSUIRequest | ReporteSUIResponse | Estructura de reporte para el portal SUI |
| POST | `/aquai/tarifas/calcular` | TarifaRequest | TarifaResponse | Tarifas CRA por estrato |
| POST | `/aquai/verificar/res0330` | VerificacionRes0330Request | VerificacionRes0330Response | Verificar requisitos de la Res. 0330/2017 (cámaras de caída, SUDS) con vigencia |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Los coeficientes IDF de ras2000_tablas.py no tienen fuente citable y se marcan como referencia no verificada (CLAUDE.md).

### Cómo correr las pruebas

```bash
cd packages/motor-aquai
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
