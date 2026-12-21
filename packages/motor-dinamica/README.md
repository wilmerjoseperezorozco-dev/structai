# motor-dinamica — F1 (#1241)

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

## Verificación independiente (#1245)

- Vibración libre y cargas generales: la ecuación de movimiento se integra con Runge–Kutta de 4.º orden, con
  Δt ≤ Tn/400 y cortes en los quiebres de la carga, y se compara con la solución cerrada en cada punto de salida. El
  decremento se recalcula como ln(u(t)/u(t + Td)) con la integración.
- Armónica: la solución u(t) = A·sin(ωt − φ) se sustituye en la ecuación con derivadas por diferencias centrales, y la
  fuerza transmitida k·u + c·u̇ se muestrea en un periodo contra p0·TR.
- Si un residuo supera la tolerancia (10⁻⁵ relativa en desplazamientos, 10⁻⁴ en la armónica), el motor se abstiene.

## Abstenciones y cotas

- Cargas generales con ξ ≥ 1: las fórmulas son las del sistema subamortiguado.
- Resonancia sin amortiguamiento (ξ = 0 y ω = ωn): la amplitud estacionaria no está acotada.
- Duración mayor que 200 periodos naturales; hasta 4001 puntos de salida.
- Cotas: m ≤ 10⁹ kg, k ≤ 10¹³ N/m, ξ ≤ 10, fuerzas ≤ 10¹⁰ N.

## Pendiente (F2 y F3 del issue)

Newmark y diferencia central con su criterio de estabilidad, espectro desde un acelerograma declarado comparado con
NSR-10 A.2, edificio de cortante de varios GDL verificado contra el modal existente, y 1 GDL elastoplástico (R–μ–T).

## Pruebas

`python -m pytest -q packages/motor-dinamica/tests`
