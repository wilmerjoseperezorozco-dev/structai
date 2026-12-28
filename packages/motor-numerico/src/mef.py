"""Elementos finitos: placa delgada apoyada en sus cuatro bordes, con suelo elástico debajo si se declara.

Elemento rectangular ACM de 12 grados (w, ∂w/∂x, ∂w/∂y por nudo); K = ∫BᵀDB + k·∫NᵀN con Gauss 4 × 4. Referencia: serie doble de
Navier, que con suelo de Winkler solo suma k al denominador.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

_EXP = ((0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2), (3, 0), (2, 1), (1, 2), (0, 3), (3, 1), (1, 3))


def _d(c: int, k: int) -> float:
    return math.prod(range(c - k + 1, c + 1)) if k <= c else 0.0


def _fila(x, y, dx, dy):
    return np.array([_d(a, dx) * _d(b, dy) * (x ** (a - dx) if a >= dx else 0.0) * (y ** (b - dy) if b >= dy else 0.0) for a, b in _EXP])


def _elemento(a, b, D, nu, k):
    esq = ((0.0, 0.0), (a, 0.0), (a, b), (0.0, b))
    C = np.array([_fila(x, y, *o) for x, y in esq for o in ((0, 0), (1, 0), (0, 1))])
    Ci = np.linalg.inv(C)
    Dm = D * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    g, wg = np.polynomial.legendre.leggauss(4)
    K, f = np.zeros((12, 12)), np.zeros(12)
    for gx, wx in zip(g, wg):
        for gy, wy in zip(g, wg):
            x, y, w = a * (1 + gx) / 2, b * (1 + gy) / 2, wx * wy * a * b / 4
            B = np.array([_fila(x, y, 2, 0), _fila(x, y, 0, 2), 2 * _fila(x, y, 1, 1)])
            N = _fila(x, y, 0, 0)
            K += w * (B.T @ Dm @ B + k * np.outer(N, N))
            f += w * N
    return Ci.T @ K @ Ci, Ci.T @ f, Ci


def placa(lx, ly, D, nu, q, k, n):
    """(w, Mx, My) en el centro con n × n elementos (n par). q en kN/m², D en kN·m, k en kN/m³."""
    a, b = lx / n, ly / n
    Ke, fe, Ci = _elemento(a, b, D, nu, k)
    m = n + 1
    i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    base = (i * m + j).ravel()
    nud = np.stack([base, base + m, base + m + 1, base + 1], 1)
    gl = (nud[:, :, None] * 3 + np.arange(3)).reshape(len(base), 12)
    K = coo_matrix((np.tile(Ke.ravel(), len(base)), (np.repeat(gl, 12, 1).ravel(), np.tile(gl, (1, 12)).ravel())), shape=(3 * m * m,) * 2).tocsr()
    F = np.zeros(3 * m * m)
    np.add.at(F, gl.ravel(), np.tile(fe * q, len(base)))
    I, J = np.divmod(np.arange(m * m), m)
    enx, eny = (I == 0) | (I == n), (J == 0) | (J == n)          # w = 0 en el borde y giro nulo a lo largo de él
    fijo = np.zeros((m * m, 3), bool)
    fijo[:, 0], fijo[:, 2], fijo[:, 1] = enx | eny, enx, eny
    lib = ~fijo.ravel()
    u = np.zeros(3 * m * m)
    u[lib] = spsolve(K[lib][:, lib].tocsc(), F[lib])
    c = n // 2
    sx = sy = 0.0
    for di, dj, x, y in ((0, 0, 0, 0), (-1, 0, a, 0), (-1, -1, a, b), (0, -1, 0, b)):     # promedio de los 4 elementos del centro
        e = (c + di) * n + c + dj
        co = Ci @ u[gl[e]]
        sx += _fila(x, y, 2, 0) @ co / 4
        sy += _fila(x, y, 0, 2) @ co / 4
    return u[3 * (c * m + c)], -D * (sx + nu * sy), -D * (sy + nu * sx)


def navier(lx, ly, D, nu, q, k, x=None, terminos=199):
    x = lx / 2 if x is None else x
    r = np.arange(1, terminos + 1, 2)
    m, n = np.meshgrid(r, r, indexing="ij")
    am, bn = (m * math.pi / lx) ** 2, (n * math.pi / ly) ** 2
    A = 16 * q / (math.pi ** 2 * m * n) / (D * (am + bn) ** 2 + k) * np.sin(m * math.pi * x / lx) * np.sin(n * math.pi / 2)
    return float(A.sum()), float(D * (A * (am + nu * bn)).sum()), float(D * (A * (bn + nu * am)).sum())
