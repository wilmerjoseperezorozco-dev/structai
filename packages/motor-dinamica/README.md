# motor-dinamica — F1, F2 y F3 (#1241)

<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->

## Dinámica estructural (1 GDL)

Fundamento de dinámica (#1241 F1): sistema de un grado de libertad en vibración libre (sin, sub, crítico y sobreamortiguado, decremento logarítmico), respuesta estacionaria a carga armónica y desbalance rotatorio (Rd, Rv, Ra, fase, transmisibilidad) y respuesta a impulso, escalón, rampa, pulso rectangular y carga tabulada por la integral de Duhamel exacta (F1); integración paso a paso por Newmark (aceleración promedio y lineal) y diferencia central con su criterio de estabilidad, y espectro de respuesta Sd/PSv/PSa desde un acelerograma declarado comparado con el espectro de diseño NSR-10 A.2.6 (F2); edificio de cortante de varios GDL con modos, masas efectivas, respuesta espectral SRSS/CQC y superposición modal en el tiempo, y 1 GDL elastoplástico con ductilidad demandada y R–μ–T (F3). Cada respuesta se verifica con el equilibrio dinámico o la integración Runge–Kutta 4 de la ecuación de movimiento.

| Ficha | |
|---|---|
| Estado | **con endpoint, despliegue sin verificar** |
| Normas y métodos | Dinámica estructural de 1 GDL: m·ü + c·u̇ + k·u = p(t), integral de Duhamel, Newmark; fundamento del espectro NSR-10 A.2 y del análisis modal; NSR-10 A.2.6 (A.2.6-1 a A.2.6-6) para la comparación del espectro |
| Endpoints | 7 (7 con salida declarada) |
| Contrato uniforme `ResultadoMotor` | sí |
| Pruebas del paquete | 38 funciones en 3 archivos |
| En el CI (job `test-motores`) | sí |
| Despliegue en producción | sin atestar |

### Endpoints

| Método | Ruta | Entrada | Salida | Resumen |
|---|---|---|---|---|
| POST | `/dinamica/armonica` | SolicitudArmonica | ResultadoArmonica | Respuesta estacionaria a carga armónica o desbalance rotatorio: Rd, fase y transmisibilidad |
| POST | `/dinamica/carga-general` | SolicitudCargaGeneral | ResultadoCargaGeneral | Respuesta a impulso, escalón, rampa, pulso rectangular o carga tabulada (Duhamel exacta) |
| POST | `/dinamica/edificio-cortante` | SolicitudEdificioCortante | ResultadoEdificioCortante | Edificio de cortante de varios GDL: modos, masas efectivas, respuesta espectral NSR-10 (SRSS y CQC) y superposición modal en el tiempo |
| POST | `/dinamica/elastoplastico` | SolicitudElastoplastico | ResultadoElastoplastico | 1 GDL elastoplástico bilineal ante un acelerograma: ductilidad demandada, R–μ–T y balance de energía |
| POST | `/dinamica/espectro` | SolicitudEspectro | ResultadoEspectro | Espectro de respuesta (Sd, PSv, PSa) desde un acelerograma declarado, comparado con NSR-10 A.2.6 |
| POST | `/dinamica/integracion` | SolicitudIntegracion | ResultadoIntegracion | Integración paso a paso de 1 GDL: Newmark (aceleración promedio o lineal) o diferencia central, con criterio de estabilidad |
| POST | `/dinamica/vibracion-libre` | SolicitudVibracionLibre | ResultadoVibracionLibre | Vibración libre de 1 GDL (sin, sub, crítico y sobreamortiguado), decremento logarítmico |

Todas las rutas existen también con el prefijo `/v1`. Contrato completo: [`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).

### Límites conocidos

- Sistema lineal elástico de 1 GDL con amortiguamiento viscoso; m, k y ξ los declara quien llama.
- Cargas generales solo con ξ < 1 y condiciones iniciales nulas; la duración se limita a 200 periodos naturales.
- Espectro: Sd durante el registro (no la vibración libre posterior), pseudoespectros y comparación con A.2.6 solo con ξ = 5 %; un registro sin escalar no es un sismo de diseño.
- Edificio de cortante: losas rígidas, masa por piso, sin torsión; respuesta elástica sin R ni ajuste de A.5.4.5.
- Elastoplástico bilineal con endurecimiento cinemático: sin degradación ni estrangulamiento; R aquí es f0/fy, no el R0 de la NSR-10.

### Cómo correr las pruebas

```bash
cd packages/motor-dinamica
pytest tests/ -q
```

Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero (Ley 400 de 1997).

<!-- ficha-catalogo:fin -->

Fundamento de dinámica estructural: el sistema de un grado de libertad (1 GDL), `m·ü + c·u̇ + k·u = p(t)`, del que salen
el espectro de respuesta y el análisis modal que StructAI ya usa en `motor-analisis`. Unidades SI: kg, N/m, N, m, s.
La masa, la rigidez y la razón de amortiguamiento ξ las declara quien llama; no hay valores por defecto.

## Qué calcula

- **Vibración libre** (`POST /dinamica/vibracion-libre`): ωn, Tn, c, ωd y régimen (sin, sub, crítico o
  sobreamortiguado), la historia u(t) en forma cerrada y el decremento logarítmico δ = 2πξ/√(1−ξ²).
- **Carga armónica** (`POST /dinamica/armonica`): fuerza p0·sin ωt o desbalance rotatorio me·e·ω². Da la respuesta
  estacionaria: Rd = 1/√((1−r²)² + (2ξr)²), Rv, Ra, la fase, la transmisibilidad TR = Rd·√(1 + (2ξr)²) y la frecuencia
  del máximo de Rd.
- **Cargas generales** (`POST /dinamica/carga-general`): impulso, escalón, rampa con subida, pulso rectangular y carga
  tabulada lineal por tramos. La respuesta se obtiene superponiendo las respuestas cerradas a escalón, rampa e
  impulso, que equivale a la integral de Duhamel exacta para una carga lineal por tramos.

## F2: integración numérica y espectro

- **Integración paso a paso** (`POST /dinamica/integracion`): Newmark de aceleración promedio (γ = 1/2, β = 1/4,
  incondicionalmente estable), Newmark de aceleración lineal (β = 1/6, estable si Δt/Tn < √3/π = 0,551) y diferencia
  central (explícito, estable si Δt/Tn < 1/π = 0,318). Si Δt viola el criterio, el motor se abstiene. La carga es una
  fuerza tabulada o una aceleración de la base (p = −m·ag). Para aceleración promedio se informa el alargamiento del
  periodo ≈ (π²/12)(Δt/Tn)².
- **Espectro de respuesta** (`POST /dinamica/espectro`): desde un acelerograma con fuente y unidad declaradas, Sd,
  PSv = ωn·Sd y PSa = ωn²·Sd para cada periodo. Se calculan con la recurrencia exacta para excitación lineal entre
  muestras. Con ξ = 5 % y los parámetros Aa, Av, Fa, Fv e I declarados, se compara con el espectro de diseño de
  NSR-10 A.2.6: meseta 2,5·Aa·Fa·I hasta TC (A.2.6-3), 1,2·Av·Fv·I/T hasta TL (A.2.6-1) y 1,2·Av·Fv·TL·I/T² después
  (A.2.6-5, rama de la figura A.2.6-1). Se informan también T0, TC y TL.

## Verificación independiente (#1245)

- Vibración libre y cargas generales: la ecuación de movimiento se integra con Runge–Kutta de 4.º orden, con
  Δt ≤ Tn/400 y cortes en los quiebres de la carga, y se compara con la solución cerrada en cada punto de salida. El
  decremento se recalcula como ln(u(t)/u(t + Td)) con la integración.
- Armónica: la solución u(t) = A·sin(ωt − φ) se sustituye en la ecuación con derivadas por diferencias centrales, y la
  fuerza transmitida k·u + c·u̇ se muestrea en un periodo contra p0·TR.
- Integración: el equilibrio m·ü + c·u̇ + k·u = p se comprueba en cada paso, y la historia se compara con una referencia
  RK4 fina. Esa diferencia es el error de discretización del método: se informa, y se advierte si pasa de 5 %.
- Espectro: en el periodo del máximo de PSa y en los dos extremos, Sd se recalcula con RK4 de paso T/200.
- Si un residuo supera la tolerancia (10⁻⁵ relativa en desplazamientos, 10⁻⁴ en la armónica), el motor se abstiene.

## Abstenciones y cotas

- Cargas generales con ξ ≥ 1: las fórmulas son las del sistema subamortiguado.
- Resonancia sin amortiguamiento (ξ = 0 y ω = ωn): la amplitud estacionaria no está acotada.
- Duración mayor que 200 periodos naturales; hasta 4001 puntos de salida.
- Diferencia central y aceleración lineal con Δt fuera de su límite de estabilidad.
- Acelerograma sin unidad o sin fuente, o con muestras por encima de 100 m/s² (unidad equivocada).
- Cotas: m ≤ 10⁹ kg, k ≤ 10¹³ N/m, ξ ≤ 10, fuerzas ≤ 10¹⁰ N.

## F3: varios GDL y no linealidad

- **Edificio de cortante** (`POST /dinamica/edificio-cortante`): masas por piso y rigideces de entrepiso. Calcula los
  modos (K·φ = ω²·M·φ), los factores de participación, las masas efectivas y cuántos modos se necesitan para el 90 %
  (A.5.4-1/2). Con `nsr10` y ξ = 5 % da la respuesta espectral por modo y combinada por SRSS y CQC. Con `acelerograma`
  da la superposición modal en el tiempo: desplazamientos y derivas máximos por piso y cortante basal.
- **1 GDL elastoplástico** (`POST /dinamica/elastoplastico`): ley bilineal con endurecimiento cinemático (α). La
  resistencia se da como fy o como R = f0/fy. Calcula la ductilidad demandada μ, el desplazamiento residual, las
  incursiones en fluencia y el balance de energía, y lo compara con las reglas de igual desplazamiento (μ = R) y de
  igual energía (μ = (R² + 1)/2).

Verificación independiente:
- **Edificio de cortante:**
  - residuo de K·φ = ω²·M·φ, ortogonalidad ΦᵀMΦ = I y ΣM̄ = M;
  - la superposición modal se compara con la integración directa del sistema acoplado por Newmark con Δt ≤ Tmín/200;
  - la CQC coincide con la del modal 3D existente (`motor-analisis`, prueba del router).
- **Elastoplástico:** balance de energía E_K + E_D + E_S = E_I, y el máximo se compara con una diferencia central
  explícita con Δt ≤ T/400.

## Pruebas

`python -m pytest -q packages/motor-dinamica/tests`
