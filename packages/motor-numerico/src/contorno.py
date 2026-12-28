"""Elementos de contorno: flujo potencial alrededor de una pila elíptica en agua sin límites.

Solo se divide el borde de la pila; el medio infinito entra en la solución fundamental ln(r)/2π. Paneles rectos de valor constante:
φ/2 + ∮φ·∂G/∂n = U·x. Referencia exacta: velocidad en la superficie de la elipse; la máxima es U·(1 + b/a).
"""
from __future__ import annotations

import math

import numpy as np


def pila(a, b, U, n):
    """(ángulo excéntrico, velocidad tangencial) en los n paneles; a paralelo al flujo, b transversal."""
    th = 2 * math.pi * np.arange(n + 1) / n
    P = np.stack([a * np.cos(th), b * np.sin(th)], 1)
    A, B = P[:-1], P[1:]
    C = (A + B) / 2
    # ∮∂G/∂n de un panel recto = ángulo con que se ve desde el punto / 2π, sin cuadratura
    va, vb = A[None] - C[:, None], B[None] - C[:, None]
    ang = np.arctan2(va[..., 0] * vb[..., 1] - va[..., 1] * vb[..., 0], (va * vb).sum(-1))
    # Dominio exterior: φ_i = U·x_i + Σ_j φ_j·(ángulo_ij)/2π, con el salto de 1/2 del propio panel
    M = 0.5 * np.eye(n) + ang * (1 - np.eye(n)) / (2 * math.pi)
    phi = np.linalg.solve(M, U * C[:, 0])
    ds = np.linalg.norm(B - A, axis=1)
    dist = (ds + np.roll(ds, -1)) / 2                          # entre centros de paneles vecinos
    der = (np.roll(phi, -1) - phi) / dist
    izq = np.roll(der, 1)
    d1, d2 = np.roll(dist, 1), dist
    v = (izq * d2 + der * d1) / (d1 + d2)
    return th[:-1] + math.pi / n, v


def exacta(a, b, U, th):
    return -U * (a + b) * np.sin(th) / np.sqrt((a * np.sin(th)) ** 2 + (b * np.cos(th)) ** 2)
