# motor-gerencia

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Gerencia de obra

Programación de obra por ruta crítica (CPM/PDM con relaciones FC, CC, FF y CF, holguras y fechas con festivos de Colombia), valor ganado (CPI, SPI, EAC) y modelos de aprendizaje automático para riesgo, pronóstico, fecha de término y anomalías sobre el avance de obra. Ingeniería económica (#1244 F1): conversión de tasas nominales, efectivas y anticipadas, factores de interés compuesto, comparación de alternativas (VPN, equivalente anual, TIR, TIR modificada, beneficio/costo y recuperación, con vidas distintas por MCM u horizonte común), sensibilidad y punto de equilibrio, y depreciación. Obra (#1244 F2): flujo de caja sobre el programa con anticipo, actas, retención y deducciones declaradas, capital de trabajo máximo y su costo, curva S temprana y tardía con avance real (SPI, CPI), y nivelación o asignación limitada de recursos revisada relación por relación.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | PMI, Practice Standard for Earned Value Management; Ley 51 de 1983 (festivos) |
| Endpoints | 17 (17 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 101 funciones en 10 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/gerencia/economia/alternativas` | SolicitudAlternativas | ResultadoAlternativasMotor | VPN, CAUE, TIR, TIR modificada, beneficio/costo y recuperación, con vidas distintas |
| POST | `/gerencia/economia/depreciacion` | SolicitudDepreciacion | ResultadoDepreciacionMotor | Depreciación en línea recta, saldo decreciente o unidades de producción |
| POST | `/gerencia/economia/sensibilidad` | SolicitudSensibilidad | ResultadoSensibilidadMotor | Sensibilidad del VPN y punto de equilibrio por variable |
| POST | `/gerencia/economia/tasas` | SolicitudTasas | ResultadoTasasMotor | Conversión de tasas (nominal, efectiva, anticipada) y factores de interés compuesto |
| POST | `/gerencia/evm/portafolio` | PortfolioRequest | PortafolioResponse | Trazabilidad cruzada multi-obra: rankings, agregados y alertas |
| POST | `/gerencia/evm/snapshot` | SnapshotKPIRequest | SnapshotKPIResponse | KPIs EVM (CPI/SPI/QPI/PPI/SV/CV/TCPI/EAC) de un único período |
| GET | `/gerencia/glosario` | — | Dict[str, MetaKPI] | Metadatos de los KPIs EVM (fórmula, unidad, rangos) |
| POST | `/gerencia/ml/anomalias` | ProjectSeriesRequest | AnomaliasResponse | Detección de anomalías (z-score) en la serie de un KPI |
| POST | `/gerencia/ml/correlacion` | ProjectSeriesRequest | CorrelacionResponse | Matriz de correlación de Pearson entre CPI/SPI/QPI/PPI |
| POST | `/gerencia/ml/fecha-termino` | ProjectSeriesRequest | FechaTerminoResponse | Estimación de fecha de término revisada según SPI actual |
| POST | `/gerencia/ml/forecast` | ProjectSeriesRequest | ForecastResponse | Proyección de KPIs para los próximos N períodos (regresión lineal) |
| POST | `/gerencia/ml/riesgo` | ProjectSeriesRequest | RiesgoResponse | Score de riesgo compuesto 0-100 basado en tendencias de CPI/SPI/QPI/PPI |
| POST | `/gerencia/obra/flujo-caja` | SolicitudFlujoObra | ResultadoFlujoObraMotor | Flujo de caja de obra con anticipo, actas y retención, capital de trabajo, curva S y avance real |
| POST | `/gerencia/obra/recursos` | SolicitudRecursos | ResultadoRecursosMotor | Nivelación de recursos en las holguras o asignación con capacidad limitada |
| POST | `/gerencia/programacion/cpm` | SolicitudProgramacion | ResultadoProgramacion | Programación de obra: ruta crítica CPM/PDM (FC, CC, FF, CF con desfases), holguras y fechas con festivos de Colombia |
| GET | `/gerencia/programacion/festivos/{anio}` | — | FestivosColombia | Festivos de Colombia de un año (Ley 51 de 1983) |
| GET | `/gerencia/salud` | — | SaludGerencia | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- QPI y PPI son índices propios, fuera del estándar del PMI (src/contrato_api.py).
- El contrato uniforme cubre /gerencia/evm/snapshot; los modelos de /gerencia/ml/* son regresiones y z-score sin validación contra obras reales.
- Programación (#446): días laborables enteros, sin fechas impuestas; falta validar contra redes de textos publicados y enlazar con APU y PERT (src/programacion.py).
- Ingeniería económica (#1244): todas las tasas las declara el usuario; no da TIR con varios cambios de signo ni compara vidas distintas sin método declarado. No es asesoría financiera ni tributaria (src/economia.py).
- Obra (#1244 F2): costos uniformes en cada actividad, periodos de igual número de días laborables y precios sin reajuste; los recursos se asignan con heurísticas que no garantizan el óptimo (src/obra.py).

### Cómo correr las pruebas

```bash
cd packages/motor-gerencia
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
