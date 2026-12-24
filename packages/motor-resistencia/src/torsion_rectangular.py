"""Torsión de St. Venant en la sección rectangular maciza (#1239), por la solución exacta en serie.

Con t ≤ b (t el lado corto), la función de esfuerzos de Prandtl es (Timoshenko y Goodier, Teoría de la elasticidad):
    Φ = (8Gθt²/π³) Σ_{n impar} (−1)^((n−1)/2)/n³ · [1 − cosh(nπx/t)/cosh(nπb/2t)] · cos(nπy/t)
con −b/2 ≤ x ≤ b/2 y −t/2 ≤ y ≤ t/2; τzx = ∂Φ/∂y, τzy = −∂Φ/∂x y T = 2∫Φ dA. De ahí:
    J = β·b·t³,  β = (1/3)[1 − (192/π⁵)(t/b) Σ tanh(nπb/2t)/n⁵]
    τmáx = T/(α·b·t²) en el centro del lado largo, con α = β/k y k = 1 − (8/π²) Σ 1/(n²·cosh(nπb/2t)).
A diferencia del círculo, la sección alabea, el esfuerzo es nulo en las esquinas y no crece con la distancia al centro:
el máximo está en el punto del contorno más cercano al centro.
"""
from __future__ import annotations

import math

import numpy as np

_N = np.arange(1, 4002, 2, dtype=float)          # n impares; la serie de esfuerzos converge como 1/n²
_SG = np.where(((_N - 1) / 2) % 2 == 0, 1.0, -1.0)


def _cosh_cociente(a: np.ndarray, c: np.ndarray) -> np.ndarray:
    """cosh(a)/cosh(c) para a ≤ c sin desbordar."""
    return np.exp(a - c) * (1 + np.exp(-2 * a)) / (1 + np.exp(-2 * c))


def coeficientes(b: float, t: float) -> tuple[float, float, float]:
    """(β, α, k) para lados b ≥ t."""
    if t > b:
        b, t = t, b
    c = _N * math.pi * b / (2 * t)
    beta = (1 - 192 / math.pi ** 5 * (t / b) * float(np.sum(np.tanh(c) / _N ** 5))) / 3
    sech = 2 * np.exp(-c) / (1 + np.exp(-2 * c))
    k = 1 - 8 / math.pi ** 2 * float(np.sum(sech / _N ** 2))
    return beta, beta / k, k


def esfuerzos_en(x: float, y: float, b: float, h: float, T_nmm: float) -> tuple[float, float]:
    """(τzx, τzy) en MPa en el punto (x, y) de un rectángulo b (en x) × h (en y) bajo T (N·mm, antihorario)."""
    girar = h > b
    if girar:                                    # se resuelve con el lado largo en x y se vuelve a girar
        x, y, b, h = y, -x, h, b
    t = h
    beta, _, _ = coeficientes(b, t)
    g_theta = T_nmm / (beta * b * t ** 3)
    a = _N * math.pi * abs(x) / t
    c = _N * math.pi * b / (2 * t)
    w = _SG / _N ** 2
    s = math.copysign(1.0, x) if x else 0.0
    sinh_c = np.exp(a - c) * (1 - np.exp(-2 * a)) / (1 + np.exp(-2 * c))
    dphi_dy = -8 * g_theta * t / math.pi ** 2 * float(np.sum(w * (1 - _cosh_cociente(a, c)) * np.sin(_N * math.pi * y / t)))
    dphi_dx = -8 * g_theta * t / math.pi ** 2 * float(np.sum(w * s * sinh_c * np.cos(_N * math.pi * y / t)))
    tzx, tzy = dphi_dy, -dphi_dx
    if girar:                                    # vector del sistema local girado −90° → global
        tzx, tzy = -tzy, tzx
    return tzx, tzy
