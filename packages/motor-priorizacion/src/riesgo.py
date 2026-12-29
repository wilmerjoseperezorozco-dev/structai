"""Índice de riesgo por vivienda a partir de fragilidad lognormal (V2, #379).

Para una tipología con estados de daño crecientes i = 1…n (p. ej. leve, moderado, extenso, colapso):
    P(DS ≥ i | IM) = Φ( ln(IM / mediana_i) / β_i )
    P(DS = i | IM) = P(DS ≥ i) − P(DS ≥ i+1)
    razón de pérdida esperada = Σ P(DS = i | IM) · razón_i            (fracción del valor de reposición)

Pérdida anual esperada (PAE) como fracción del valor, con una curva de amenaza λ(IM) (tasa anual de excedencia):
    PAE ≈ Σ_k ½ [L(a_k) + L(a_k+1)] · (λ_k − λ_k+1)  +  L(a_n) · λ_n
El último término supone que por encima de la mayor intensidad dada la pérdida no crece: es una cota inferior de esa cola.
La pérdida por eventos con intensidad menor que la primera de la curva NO se suma, y con la curva sola no se puede deducir (#702):
empiece la curva donde el daño ya sea despreciable.

Estos resultados pueden alimentar `riesgo_base` y `riesgo_residual` de la priorización. No reemplazan un estudio de riesgo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Fragilidad:
    mediana: float  # intensidad con 50 % de probabilidad de alcanzar o superar el estado (misma unidad que IM)
    beta: float     # desviación estándar del logaritmo


def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _validar_fragilidades(fragilidades: list[Fragilidad]) -> None:
    for f in fragilidades:
        if not (f.mediana > 0 and f.beta > 0) or not (math.isfinite(f.mediana) and math.isfinite(f.beta)):
            raise ValueError("cada fragilidad necesita mediana > 0 y beta > 0")
    if any(b <= a for a, b in zip([f.mediana for f in fragilidades], [f.mediana for f in fragilidades][1:])):
        raise ValueError("las medianas deben crecer con la severidad del estado de daño")


def _validar(fragilidades: list[Fragilidad], razones: list[float]) -> None:
    if not fragilidades or len(fragilidades) != len(razones):
        raise ValueError("debe haber una razón de pérdida por cada estado de daño")
    _validar_fragilidades(fragilidades)
    if any(not 0 <= r <= 1 for r in razones) or any(b < a for a, b in zip(razones, razones[1:])):
        raise ValueError("las razones de pérdida deben estar entre 0 y 1 y no decrecer con la severidad")


def probabilidades_estados(im: float, fragilidades: list[Fragilidad]) -> list[float]:
    """P(DS = i | IM) para cada estado. Si las curvas se cruzan en esta intensidad (betas distintas) es un error, no se recorta."""
    if not (im > 0 and math.isfinite(im)):
        raise ValueError("la intensidad debe ser positiva y finita")
    _validar_fragilidades(fragilidades)
    excedencia = [_phi(math.log(im / f.mediana) / f.beta) for f in fragilidades] + [0.0]
    probs = [excedencia[i] - excedencia[i + 1] for i in range(len(fragilidades))]
    if any(p < -1e-12 for p in probs):
        raise ValueError(f"las curvas de fragilidad se cruzan en IM = {im}: P(DS ≥ i+1) > P(DS ≥ i); revise medianas y betas")
    return [max(0.0, p) for p in probs]


def razon_perdida_esperada(im: float, fragilidades: list[Fragilidad], razones: list[float]) -> float:
    _validar(fragilidades, razones)
    return sum(p * r for p, r in zip(probabilidades_estados(im, fragilidades), razones))


def perdida_anual_esperada(curva: list[tuple[float, float]], fragilidades: list[Fragilidad], razones: list[float]) -> float:
    """`curva`: [(IM, tasa anual de excedencia)] con IM creciente y tasa decreciente."""
    if len(curva) < 2:
        raise ValueError("la curva de amenaza necesita al menos dos puntos")
    ims = [a for a, _ in curva]
    tasas = [t for _, t in curva]
    if not all(math.isfinite(t) for t in tasas):                 # #702: NaN pasaba las comparaciones
        raise ValueError("las tasas de excedencia deben ser finitas")
    if any(b <= a for a, b in zip(ims, ims[1:])) or any(b > a for a, b in zip(tasas, tasas[1:])) or any(t < 0 for t in tasas):
        raise ValueError("la curva de amenaza debe tener IM creciente y tasa de excedencia no creciente y no negativa")
    perdidas = [razon_perdida_esperada(a, fragilidades, razones) for a in ims]
    pae = sum(0.5 * (perdidas[k] + perdidas[k + 1]) * (tasas[k] - tasas[k + 1]) for k in range(len(ims) - 1))
    return pae + perdidas[-1] * tasas[-1]
