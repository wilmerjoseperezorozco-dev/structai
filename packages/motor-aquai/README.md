# motor-aquai

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## AquAI — acueducto y alcantarillado

Proyección de población, caudales, hidráulica (Manning, Hazen-Williams, golpe de ariete, bombeo), hidrología por el método racional (con la curva IDF de la estación que declare el usuario; consulta aparte de estaciones y precipitación del IDEAM), PTAP, PTAR, lagunas, tarifas CRA y verificación normativa.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Resolución 0330 de 2017 (reemplazó al RAS 2000); Metodología tarifaria CRA |
| Endpoints | 20 (20 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 246 funciones en 17 archivos |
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
| POST | `/aquai/hidrologia/caudal-minimo` | SolicitudCaudalMinimo | CaudalMinimo | Caudal mínimo Q95 de TAMIZAJE en ríos permanentes sin aforo (CANDIDATA, #1568) |
| POST | `/aquai/hidrologia/caudal-regional` | SolicitudCaudalRegional | CaudalRegional | Caudal máximo de TAMIZAJE en sitios sin aforo (área y lluvia de la cuenca, #1562) |
| GET | `/aquai/hidrologia/estaciones-ideam` | — | EstacionesIdeamResponse | Estaciones IDEAM cercanas al proyecto (dato real de referencia) |
| GET | `/aquai/hidrologia/precipitacion-ideam` | — | PrecipitacionIdeamResponse | Observaciones recientes de precipitación IDEAM (dato real, sin validar) |
| POST | `/aquai/poblacion` | PoblacionRequest | PoblacionResponse | Proyección de población de diseño |
| POST | `/aquai/reporte/memoria` | SolicitudMemoria | archivo application/pdf | Generar memoria de cálculo en PDF |
| GET | `/aquai/salud` | — | SaludAquAI | Salud |
| POST | `/aquai/saneamiento/lagunas` | SolicitudLagunas | ResultadoLagunas | Sistema lagunar en serie: anaerobia, facultativa y maduración óptimas (Res. 0330) |
| POST | `/aquai/saneamiento/ptap` | PTAPRequest | ResultadoPTAP | Dimensionar PTAP (contrato ResultadoMotor; detalle en `valor`) |
| POST | `/aquai/saneamiento/ptar` | PTARRequest | ResultadoPTAR | Dimensionar PTAR (contrato ResultadoMotor; detalle en `valor`) |
| POST | `/aquai/sui/reporte` | ReporteSUIRequest | ReporteSUIResponse | Estructura de reporte para el portal SUI |
| POST | `/aquai/tarifas/calcular` | TarifaRequest | TarifaResponse | Tarifas CRA por estrato |
| POST | `/aquai/verificar/res0330` | VerificacionRes0330Request | VerificacionRes0330Response | Verificar requisitos de la Res. 0330/2017 (cámaras de caída, SUDS) con vigencia |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Las curvas IDF embebidas son ilustrativas, sin fuente citable: el resultado sale NO_DIMENSIONABLE. Con la curva de una estación, la procedencia la declara el usuario y StructAI no la comprueba (#1198).
- Sin K1 y K2 de macromedición o justificados usa los topes del Art. 47 y lo declara escenario preliminar (#1222).

### Cómo correr las pruebas

```bash
cd packages/motor-aquai
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
