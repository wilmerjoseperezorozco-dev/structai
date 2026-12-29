# motor-geometria

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Geometría (ángulos, triángulos, semejanza y componentes)

Base geométrica de los demás motores (#1282, fases G0 y G1): conversión exacta de ángulos entre grados decimales, grados-minutos-segundos, radianes, grados centesimales, azimut y rumbo; resolución de triángulos LLL, LAL, ALA, AAL y LLA, este con 0, 1 o 2 soluciones declaradas y el intervalo que deja la incertidumbre de la medida; triángulos semejantes; y componentes horizontal, vertical, normal y paralela sobre un plano inclinado. Cada resultado se calcula por dos métodos distintos y la respuesta trae la diferencia; si el problema está mal condicionado, se abstiene.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Geometría y trigonometría plana: ley de senos, ley de cosenos, ley de tangentes, Mollweide, Herón; 360° = 400 gon = 2π rad |
| Endpoints | 4 (4 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 26 funciones en 1 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/geometria/angulo` | SolicitudAngulo | ResultadoAngulo | Convierte un ángulo entre grados decimales, grados-minutos-segundos, radianes, gon, azimut y rumbo |
| POST | `/geometria/componentes` | SolicitudComponentes | ResultadoComponentes | Componentes horizontal, vertical, normal y paralela de una fuerza o longitud sobre un plano inclinado |
| POST | `/geometria/semejanza` | SolicitudSemejanza | ResultadoSemejanza | Lados de un triángulo semejante a otro conocido, con la razón de lados y de áreas |
| POST | `/geometria/triangulo` | SolicitudTriangulo | ResultadoTriangulo | Resuelve un triángulo (LLL, LAL, ALA, AAL o LLA con 0, 1 o 2 soluciones) por dos métodos, con intervalo de medida |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Solo figuras planas: sin curvatura terrestre, declinación magnética, convergencia de meridianos ni reducción de distancias a la horizontal.
- Los intervalos son el mínimo y el máximo de cada salida con los datos en cualquier valor de su incertidumbre (extremos más puntos críticos interiores, #1630): no son una probabilidad.
- En el caso LLA con dos soluciones no elige cuál es la real. La semejanza de los triángulos la declara quien llama.
- Polígonos y secciones, geometría analítica, curvas viales, topografía, Mohr y cerchas son las fases G2 a G7, sin hacer; los demás motores todavía usan su propia geometría (G8).

### Cómo correr las pruebas

```bash
cd packages/motor-geometria
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Base geométrica de los demás motores (épica #1282). Van las fases G0 (#1283) y G1 (#1284).

- **Dos caminos.** Cada resultado se calcula por dos métodos que no comparten fórmula y la respuesta trae la diferencia.
  Si no coinciden dentro de la tolerancia, no sale ningún número.
- **Condicionamiento.** Se informa cuánto se amplifica un error de los datos. Por encima de 10⁶ el motor se abstiene; entre
  100 y 10⁶ avisa.
- **LLA.** El caso ambiguo declara 0, 1 o 2 triángulos y no elige entre ellos.
- **Ángulos exactos.** Las conversiones se hacen en fracciones y se redondea una sola vez: nunca sale 59′60″.
- **Cotejo publicado.** D. Ortiz Soto, *Análisis de Estructuras: Problemas Resueltos* (2014), ejercicios 1.1 y 2.6, en
  `tests/test_motor_geometria.py`. Los triángulos se comprueban además con 1000 figuras al azar fabricadas desde coordenadas.
