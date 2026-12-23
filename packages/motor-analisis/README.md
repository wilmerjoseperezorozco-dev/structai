# motor-analisis

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Análisis estructural matricial

Análisis por rigidez directa de pórticos 2D (con rótulas de extremo y diagramas N, V, M y deformada) y 3D con diafragma rígido; fuerza horizontal equivalente 3D con torsión, derivas, combinaciones y envolventes; desplazamientos por trabajo virtual con temperatura y errores de fabricación, verificados contra la rigidez y Castigliano, y método de las fuerzas con redundantes declaradas verificado contra la rigidez (#1240 F2); Cross y pendiente-deflexión en pórticos sin ladeo, y líneas de influencia de vigas continuas con carga móvil declarada, verificadas por Müller-Breslau o equilibrio (#1240 F3); cargas de piso (declaradas o del avalúo de motor-cargas) trasladadas a las vigas por áreas aferentes en una o dos direcciones, con traza y combinaciones 1,4D y 1,2D + 1,6L verificadas por equilibrio (#1240 punto 7).

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título A (FHE, derivas); NSR-10 Título B (combinaciones); Trabajos virtuales, Castigliano y método de las fuerzas (análisis estructural lineal); NSR-10 B.2.4.2 (combinaciones gravitacionales de las cargas tributarias) |
| Endpoints | 10 (9 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 157 funciones en 19 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/analisis/cargas-tributarias` | SolicitudTributariasApi | ResultadoTributarias | Cargas de piso (declaradas o del avalúo de motor-cargas) trasladadas a las vigas del pórtico por áreas aferentes, con traza y combinaciones gravitacionales verificadas por equilibrio |
| POST | `/analisis/cross` | SolicitudCross | ResultadoCross | Distribución de momentos de Cross y pendiente-deflexión en pórticos sin ladeo, verificados contra la rigidez directa |
| POST | `/analisis/edificio-3d/espectral` | SolicitudEspectral3D | RespuestaEspectral3D | Edificio 3D por análisis dinámico elástico espectral (A.5.4): modos, ajuste A.5.4.5 y derivas |
| POST | `/analisis/edificio-3d/fhe` | SolicitudEdificio3D | ResultadoFHE3D | Edificio 3D por fuerza horizontal equivalente: torsión accidental, irregularidad torsional y derivas |
| POST | `/analisis/lineas-influencia` | SolicitudInfluencia | ResultadoInfluencia | Líneas de influencia de reacciones, cortante y momento en vigas continuas, con carga móvil declarada; verificadas por Müller-Breslau o equilibrio |
| POST | `/analisis/metodo-fuerzas` | SolicitudMetodoFuerzas | ResultadoMetodoFuerzas | Método de las fuerzas (flexibilidad) con las redundantes declaradas, verificado contra la rigidez directa |
| POST | `/analisis/portico` | SolicitudPortico | ResultadoPortico | Pórtico plano por rigidez directa, con verificación de equilibrio global (ΣF = 0, ΣM = 0) |
| POST | `/analisis/r-piso` | SolicitudRPiso | VerificacionRPiso | Indicador R_piso: ¿el diafragma rígido equivocará en 5 % o más? (CANDIDATA, tamizaje) |
| GET | `/analisis/salud` | — | sin esquema | Salud |
| POST | `/analisis/trabajo-virtual` | SolicitudTrabajoVirtual | ResultadoTrabajoVirtual | Desplazamiento o giro de un nudo por trabajo virtual (carga unitaria), con temperatura y errores de fabricación; verificado contra la rigidez directa y Castigliano |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Cargas tributarias: solo gravitacionales (B.2.4-1 y B.2.4-2), losa con D y L uniformes, paneles con líneas a 45°; en dos direcciones quien llama elige uniforme de igual carga total (subestima el momento de tramo) o de igual momento (sobrestima reacciones).
- Cross y pendiente-deflexión solo sin ladeo (se abstiene si algún nudo puede trasladarse); líneas de influencia solo en vigas continuas rectas de hasta 60 elementos; la carga móvil la declara quien llama, sin impacto ni carril de CCP-14.
- Método de las fuerzas solo hasta grado 6 y con redundantes que sean reacciones de apoyo; sin asentamientos. Trabajo virtual sin deformación por cortante.
- Indicador R_piso del diafragma rígido (src/diafragma_r_piso.py, #642): CANDIDATA, solo plantas regulares con al menos dos líneas de muros por dirección; en plantas irregulares se abstiene (E3 NO PASA, #644); umbral validado solo en edificios simulados.

### Cómo correr las pruebas

```bash
cd packages/motor-analisis
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
