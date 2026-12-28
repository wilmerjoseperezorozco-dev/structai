"""Lattice Boltzmann: permeabilidad de un medio poroso ideal (cilindros paralelos en malla cuadrada, flujo transversal lento).

D2Q9 con dos tiempos de relajación (TRT, parámetro mágico 3/16), pared por rebote a medio camino y fuerza uniforme. Referencia: serie de
Drummond y Tahir (1984) para el arrastre de la malla cuadrada, válida con poca fracción sólida.
"""
from __future__ import annotations

import math

import numpy as np

_E = np.array([(0, 0), (1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1)])
_W = np.array([4 / 9] + [1 / 9] * 4 + [1 / 36] * 4)
_OP = [0, 3, 4, 1, 2, 7, 8, 5, 6]


def permeabilidad_exacta(c: float) -> float:
    """k/L² con c = fracción sólida y L = separación entre ejes."""
    F = 8 * math.pi / (math.log(1 / c) - 1.476 + 2 * c - 1.774 * c ** 2 + 4.076 * c ** 3)
    return 1 / F


def permeabilidad(c: float, n: int, tol: float = 1e-7, max_pasos: int = 60000):
    """(k/L², pasos, convergió, velocidad media por columna) con n × n nudos en la celda."""
    R = n * math.sqrt(c / math.pi)
    p = np.arange(n) + 0.5 - n / 2
    X, Y = np.meshgrid(p, p, indexing="ij")
    sol = X ** 2 + Y ** 2 < R * R
    creal = float(sol.mean())
    tau_p = 1.0
    tau_m = 0.5 + 3 / 16 / (tau_p - 0.5)
    nu, Fx = (tau_p - 0.5) / 3, 1e-6
    f = np.repeat(_W[:, None, None], n, 1).repeat(n, 2).astype(float)
    ex = _E[:, 0][:, None, None]
    fuerza = 3 * _W[:, None, None] * ex * Fx
    fluido, previo, k = ~sol, 0.0, 0.0
    for paso in range(1, max_pasos + 1):
        rho = f.sum(0)
        ux = (f[1] - f[3] + f[5] - f[6] - f[7] + f[8] + Fx / 2)
        uy = (f[2] - f[4] + f[5] + f[6] - f[7] - f[8])
        eu = _E[:, 0][:, None, None] * ux + _E[:, 1][:, None, None] * uy
        w = _W[:, None, None]
        feq = w * (rho + 3 * eu)                               # Stokes: sin término cuadrático
        fo, feo = f[_OP], feq[_OP]
        g = f - (0.5 / tau_p) * (f + fo - feq - feo) - (0.5 / tau_m) * (f - fo - feq + feo) + (1 - 0.5 / tau_m) * fuerza
        for i in range(9):
            nuevo = np.roll(g[i], tuple(_E[i]), (0, 1))
            pared = np.roll(sol, tuple(_E[i]), (0, 1)) & fluido           # venía de un sólido: rebota
            f[i] = np.where(pared, g[_OP[i]], nuevo)
        f[:, sol] = _W[:, None]
        if paso % 100 == 0:
            med = float(ux[fluido].sum()) / n / n
            k = med * nu / Fx / n / n
            if abs(k / previo - 1) < tol * 100 if previo else False:
                return k, paso, True, np.where(fluido, ux, 0.0)[n // 2 - 1], creal, nu / Fx / n / n
            previo = k
    return k, max_pasos, False, np.where(fluido, ux, 0.0)[n // 2 - 1], creal, nu / Fx / n / n
