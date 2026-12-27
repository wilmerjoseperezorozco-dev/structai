# motor-geotecnia (#136)

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Cimentaciones superficiales

Capacidad portante (incluida la excéntrica), asentamientos inmediatos, por consolidación, multicapa, diferenciales y con incertidumbre Monte Carlo.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título H.4 |
| Endpoints | 8 (8 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 166 funciones en 10 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | pendiente de re-verificar (ver `docs/registro_motores.json`) |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/geotecnia/asentamiento` | SolicitudAsentamiento | ResultadoAsentamiento | Asentamiento por consolidación primaria y tiempo (NSR-10 H.4.9) |
| POST | `/geotecnia/asentamiento-montecarlo` | SolicitudMonteCarlo | ResultadoMonteCarlo | Monte Carlo del asentamiento primario con Cc y e0 inciertos (NSR-10 H.4.9.2) |
| POST | `/geotecnia/asentamiento-total` | SolicitudAsentamientoTotal | ResultadoAsentamientoTotal | Asentamiento total a 20 años: inmediato + consolidación + secundario (NSR-10 H.4.8.4, H.4.9.2) |
| POST | `/geotecnia/diferencial` | SolicitudDiferencial | ResultadoDiferencial | Asentamiento diferencial y giro (NSR-10 Tabla H.4.9-1 y H.4.9.4) |
| POST | `/geotecnia/multicapa` | SolicitudMulticapa | ResultadoMulticapa | Consolidación unidimensional multicapa en el tiempo (NSR-10 H.4.8.2) |
| POST | `/geotecnia/portante` | SolicitudPortante | ResultadoPortante | Capacidad portante de cimentación superficial (Vesić) |
| POST | `/geotecnia/portante-excentrica` | SolicitudPortanteExcentrica | ResultadoPortanteExcentrica | Capacidad portante con excentricidad e inclinación (Vesić; NSR-10 H.4.10, Tabla H.4.7-1) |
| GET | `/geotecnia/salud` | — | SaludGeotecnia | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Ninguno documentado todavía en `docs/motores.json`. Que no haya límites escritos no significa que no existan.

### Cómo correr las pruebas

```bash
cd packages/motor-geotecnia
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Asentamientos y capacidad portante de cimentaciones superficiales según el Título H de la NSR-10. Los valores
normativos se cotejaron con la NSR-10 impresa (Minvivienda / AIS, 2010; copia local fuera del repositorio, págs. H-17
a H-19).

| Función (`src/contrato_api.py`) | Endpoint | Qué calcula | NSR-10 |
|---|---|---|---|
| `asentamiento_contrato` | `POST /geotecnia/asentamiento` | Consolidación primaria última por estratos y t90 | H.4.8.2, H.4.9.2 |
| `asentamiento_total_contrato` | `…/asentamiento-total` | Inmediato + consolidación a 20 años + secundario, contra 30 / 15 cm | H.4.8.1–H.4.8.4, H.4.9.2 |
| `diferencial_contrato` | `…/diferencial` | Δ entre apoyos contiguos contra ℓ/1000, ℓ/500, ℓ/300 o ℓ/160 y giro contra ℓ/250, vano por vano: pendiente local y distorsión angular contra el más estricto; informa el vano crítico | H.4.9.3 (Tabla H.4.9-1), H.4.9.4 |
| `multicapa_contrato` | `…/multicapa` | Consolidación multicapa en el tiempo (volúmenes finitos, solución espectral) | H.4.8.2 |
| `montecarlo_contrato` | `…/asentamiento-montecarlo` | Percentiles y P(S > límite) con Cc y e0 lognormales | H.4.9.2 |
| `portante_contrato` | `…/portante` | q_ult de Vesić, carga vertical centrada | H.4.7 (Tabla H.4.7-1) |
| `portante_excentrica_contrato` | `…/portante-excentrica` | Área efectiva de Meyerhof y factores de inclinación de Vesić | H.4.7, H.4.10 |

Todas devuelven `ResultadoMotor` con supuestos, advertencias y `en_borde_dominio`. Los endpoints tienen límite de tasa y
responden 422 con la norma citada.

## Valores de la norma

| Dato | Valor | Fuente |
|---|---|---|
| FS indirecto mínimo, capacidad portante | 3,0 (D + L normal), 2,5 (D + L máxima), 1,5 (D + L normal + sismo seudoestático) | Tabla H.4.7-1 |
| Asentamiento total a 20 años | 30 cm aisladas; 15 cm entre medianeros | H.4.9.2 |
| Asentamiento diferencial | ℓ/1000 (a), ℓ/500 (b), ℓ/300 (c), ℓ/160 (d) | Tabla H.4.9-1 |
| Giro | ≤ ℓ/250 | H.4.9.4 |
| Asentamiento total | inmediato + consolidación + secundario | H.4.8.4 |

`/portante` sin `condicion_carga` conserva el comportamiento anterior, con aviso si FS < 3, porque hay llamadas reales en
producción que no la envían. Con `condicion_carga`, un FS bajo el mínimo de la tabla es un error.

## Entradas que la norma exige y el motor no supone

- σ'0 y σ'p de cada estrato, del estudio geotécnico. El motor no calcula la historia de esfuerzos.
- Es y ν para el inmediato.
- Cα por estrato, o `null` explícito. Si es `null`, el secundario es nulo y queda declarado, porque H.4.8.3 pide comprobarlo en laboratorio.
- La condición de carga de la Tabla H.4.7-1 para la capacidad excéntrica.

## Lo que NO verifica

- El asentamiento por sismo (H.4.8). Tampoco los efectos estéticos o funcionales del giro (H.4.9.4) ni la condición «siempre y cuando no se afecte» de H.4.9.2.
- El deslizamiento y el volcamiento de la zapata, ni los factores directos de la Tabla H.2.4-1.
- Las cimentaciones profundas (#118) y los macizos rocosos (H.4.8.5).
- El diferencial y el giro se revisan sobre un eje, no en planta.

## Decisiones

- **Inmediato:** semiespacio elástico, zapata flexible, en el centro (Harr; Iw del cuadrado = 1,122).
- **Consolidación a 20 años:** U(Tv a 20 años) por la serie de Terzaghi, con carga instantánea.
- **Secundario:** de tp = t(U = 95 %) a 20 años; si tp ≥ 20 años, es cero.
- **Giro:** rotación de cuerpo rígido, la pendiente de mínimos cuadrados de S(x).
- **Excentricidad:** B' = B − 2eB y L' = L − 2eL. Los factores de forma usan B'/L' y los de profundidad, Df/B real.
- **Inclinación:** el exponente m de Vesić toma la dimensión efectiva paralela a H, aunque B' y L' se intercambien.
- **Núcleo central:** una resultante fuera de él (e > B/6) se advierte y marca borde de dominio.

## Verificación

```powershell
python -m pytest packages/motor-geotecnia/tests -q
```

157 pruebas del paquete y 13 del router. Cubren:
- las constantes transcritas de la norma;
- la corrida excéntrica reescrita a mano;
- ic con φ = 0 e iq, iγ con c = 0, a mano;
- inmediato + primario + secundario sumados a mano, con Tv95 = 1,129;
- el diferencial y el giro a mano, y cada fila de la Tabla H.4.9-1;
- la multicapa de una capa contra U(0,2) = 0,504 de Terzaghi;
- Monte Carlo sin variabilidad igual al determinista, y reproducible con semilla;
- monotonicidad y rechazos de dominio.
