# motor-numerico

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Modelos numéricos (siete familias)

Tabla comparativa de elementos finitos, volúmenes finitos, diferencias finitas, elementos discretos, elementos de contorno, métodos sin malla y lattice Boltzmann, y un caso resuelto por familia con su error medido.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos |  |
| Endpoints | 2 (2 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 21 funciones en 2 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/numerico/caso` | SolicitudModeloNumerico | ResultadoModeloNumerico | Resuelve un caso con la familia elegida y mide su error contra una solución independiente |
| GET | `/numerico/familias` | — | CatalogoNumerico | Tabla de las siete familias: para qué sirve cada una, cuándo no usarla y qué tiene ya StructAI |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Casos para entender cada método; no reemplazan el modelo de un proyecto.
- Rotura de presa sin fricción y en una dimensión; roca sin rebotes; pila sin estela ni socavación; medio poroso ideal.

### Cómo correr las pruebas

```bash
cd packages/motor-numerico
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->
