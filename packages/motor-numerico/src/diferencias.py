"""Diferencias finitas: consolidación de Terzaghi, u_t = cv·u_zz, por el esquema explícito (FTCS).

Estable solo si r = cv·Δt/Δz² ≤ 1/2; con más, el error crece en cada paso y la respuesta no vale. Referencia: serie de Terzaghi.
"""
from __future__ import annotations

import math

import numpy as np


def grado_exacto(tv: float) -> float:
    if tv <= 0:
        return 0.0
    if tv < 1e-3:                                            # la serie converge despacio; aquí 2√(Tv/π) es exacta a doble precisión
        return 2 * math.sqrt(tv / math.pi)
    n = np.arange(0, 2000)
    M = math.pi * (2 * n + 1) / 2
    return float(1 - (2 / M ** 2 * np.exp(-M ** 2 * tv)).sum())


def presion_exacta(z, tv):
    n = np.arange(0, 2000)
    M = math.pi * (2 * n + 1) / 2
    return (2 / M * np.sin(np.outer(z, M)) * np.exp(-M ** 2 * tv)).sum(1)


def explicito(tv: float, r: float, n: int):
    """(z/H, u/u0, U, estable) con n intervalos en el camino de drenaje; z = 0 drena y z = H no. Estable exige r ≤ 1/2 (#1357)."""
    dz = 1 / n
    pasos = max(1, math.ceil(tv / (r * dz * dz) - 1e-9))
    rr = tv / pasos / (dz * dz)                              # r real, a lo sumo el pedido
    u = np.ones(n + 1)
    u[0] = 0.5                                               # medio salto en el borde que drena; luego 0
    for _ in range(pasos):
        w = np.r_[u, u[-2]]                                  # nudo fantasma: borde impermeable
        nuevo = u.copy()
        nuevo[1:] = u[1:] + rr * (w[2:] - 2 * w[1:-1] + w[:-2])
        nuevo[0] = 0.0
        u = nuevo
        if not np.abs(u).max() < 1e6:
            return np.linspace(0, 1, n + 1), None, None, False
    U = 1 - float((u[1:] + u[:-1]).sum() * dz / 2)
    return np.linspace(0, 1, n + 1), u, U, bool(rr <= 0.5 + 1e-9 and u.min() > -1e-6 and u.max() < 1 + 1e-6)
