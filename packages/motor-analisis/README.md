# motor-analisis

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Análisis estructural matricial

Análisis por rigidez directa de pórticos 2D y 3D con diafragma rígido; fuerza horizontal equivalente 3D con torsión, derivas, combinaciones y envolventes.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | NSR-10 Título A (FHE, derivas); NSR-10 Título B (combinaciones) |
| Endpoints | 5 (4 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 120 funciones en 13 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/analisis/edificio-3d/espectral` | SolicitudEspectral3D | RespuestaEspectral3D | Edificio 3D por análisis dinámico elástico espectral (A.5.4): modos, ajuste A.5.4.5 y derivas |
| POST | `/analisis/edificio-3d/fhe` | SolicitudEdificio3D | ResultadoFHE3D | Edificio 3D por fuerza horizontal equivalente: torsión accidental, irregularidad torsional y derivas |
| POST | `/analisis/portico` | SolicitudPortico | ResultadoPortico | Pórtico plano por rigidez directa, con verificación de equilibrio global (ΣF = 0, ΣM = 0) |
| POST | `/analisis/r-piso` | SolicitudRPiso | VerificacionRPiso | Indicador R_piso: ¿el diafragma rígido equivocará en 5 % o más? (CANDIDATA, tamizaje) |
| GET | `/analisis/salud` | — | sin esquema | Salud |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Indicador R_piso del diafragma rígido (src/diafragma_r_piso.py, #642): CANDIDATA, solo plantas regulares con al menos dos líneas de muros por dirección; en plantas irregulares se abstiene (E3 NO PASA, #644); umbral validado solo en edificios simulados.

### Cómo correr las pruebas

```bash
cd packages/motor-analisis
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
