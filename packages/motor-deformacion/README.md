# motor-deformacion

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Deformación y pandeo

Deformación de vigas (Euler-Bernoulli) y pandeo de columnas (Euler y Johnson), con incertidumbre por Monte Carlo.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Mecánica de materiales (Euler-Bernoulli, Euler, Johnson) |
| Endpoints | 1 (1 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 81 funciones en 10 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/deform` | DeformRequest | DeformResponse | Deform Analyze |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Las dimensiones y el material salen de una plantilla por clase detectada; solo la luz es dato (src/clasificador.py).
- En concreto la deflexión usa la inercia bruta, sin fisuración (NSR-10 C.9.5.2.3) ni flujo plástico, y el esfuerzo se compara contra f'c en sección homogénea: el contrato no da «cumple» para concreto (src/contrato_api.py).
- Los muros de bloque se modelan como concreto de 21 MPa (src/clasificador.py).

### Cómo correr las pruebas

```bash
cd packages/motor-deformacion
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
