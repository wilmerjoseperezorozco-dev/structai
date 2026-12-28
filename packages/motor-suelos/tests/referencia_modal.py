"""Referencia sin malla para la red de flujo bajo una tablestaca, con anchos laterales iguales o distintos (#1325).

No comparte nada con el motor: ni volúmenes finitos, ni Richardson, ni la transformación conforme. Con x′ = x·√(kz/kx) el medio es
isótropo. A cada lado de la tablestaca la carga es una serie de modos sen(λn·z), λn = (n + ½)π/T, que cumple exactos la superficie
(carga impuesta), la base y el borde lateral (impermeables). Los dos lados se unen por el flujo q(z) en la abertura d < z < T:

    q(z) = Σk αk·T2k(s)/√(1 − s²),   s = (T − z)/(T − d)

La raíz es la singularidad de la punta y los T2k pares cumplen la simetría en la base. La continuidad de la carga en la abertura da un
sistema de Galerkin pequeño; sus integrales son funciones de Bessel, ∫₀¹ T2k(s)·cos(a·s)/√(1 − s²) ds = (−1)^k·(π/2)·J2k(a).
"""
import math
from typing import NamedTuple

import numpy as np
from scipy.special import jv


class Referencia(NamedTuple):
    factor_forma: float          # q/(k·ΔH), k = √(kx·kz)
    gradiente: float             # i_salida/ΔH junto a la tablestaca
    carga_prisma: float          # exceso medio de carga en la base del prisma d × d/2, sobre ΔH


def _coth(x):
    return 1.0 / np.tanh(x)


def resolver(T, d, b1, b2, kx, kz, bases=14, modos=20000) -> Referencia:
    r = math.sqrt(kz / kx)
    B1, B2, g = b1 * r, b2 * r, T - d
    lam = (np.arange(modos) + 0.5) * math.pi / T
    k = np.arange(bases)
    # P[n, k] = ∫ base_k·sen(λn z) dz
    signo_n = np.where(np.arange(modos) % 2 == 0, 1.0, -1.0)
    P = g * math.pi / 2 * np.array([(-1.0) ** j * signo_n * jv(2 * j, lam * g) for j in k]).T
    A = (2 / T) * (P * ((_coth(lam * B1) + _coth(lam * B2)) / lam)[:, None]).T @ P
    A += g * T / (math.pi * modos)                           # cola n ≥ modos: media de J2j·J2k ~ (−1)^(j+k)/(π·λn·g)
    b = np.zeros(bases)
    b[0] = g * math.pi / 2
    alfa = np.linalg.solve(A, b)
    qn = (2 / T) * P @ alfa
    caudal = float(alfa[0] * g * math.pi / 2)                # ∫ T2k/√(1 − s²) = 0 para k > 0

    # i = Σ qn·coth(λn·B2) = Σ qn + Σ qn·(coth − 1); la primera suma tiene forma cerrada y la segunda converge exponencialmente.
    th = (np.arange(400) + 0.5) * math.pi / 800              # Gauss-Chebyshev en s = cos θ, mitad positiva
    s = np.cos(th)
    q_s = sum(alfa[j] * np.cos(2 * j * th) for j in k)
    suma = g / T * float(np.sum(q_s / np.cos(math.pi * g * s / (2 * T)))) * math.pi / 800
    grad = suma + float(np.sum(qn * (_coth(lam * B2) - 1)))

    w = min(d / 2 * r, B2)
    u = lam * B2
    # [senh(u) − senh(u − λw)]/cosh(u), sin desbordar
    dif = (1 - np.exp(-2 * u) - np.exp(-lam * w) + np.exp(lam * w - 2 * u)) / (1 + np.exp(-2 * u))
    carga = float(np.sum(qn * _coth(u) / lam * np.sin(lam * d) * dif / (lam * w)))
    return Referencia(caudal, grad, carga)
