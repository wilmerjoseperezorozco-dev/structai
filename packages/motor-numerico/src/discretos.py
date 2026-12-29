"""Elementos discretos: una roca esférica que baja por una ladera plana, con contacto elástico, amortiguado y fricción de Coulomb.

Resorte y amortiguador normales, resorte tangencial con tope μ·N y giro. Referencia exacta del sólido rígido: si tan θ ≤ 3,5·μ rueda
con a = 5/7·g·sen θ; si no, resbala con a = g·(sen θ − μ·cos θ) y α = 5·μ·g·cos θ/(2R).
"""
from __future__ import annotations

import math

G = 9.80665
HUNDIMIENTO = 1e-5         # penetración estática, en radios: contacto casi rígido


def exacta(theta, mu, L):
    """(tiempo, velocidad, giro·R, rueda)"""
    s, c = math.sin(theta), math.cos(theta)
    rueda = math.tan(theta) <= 3.5 * mu
    a = 5 / 7 * G * s if rueda else G * (s - mu * c)
    t = math.sqrt(2 * L / a)
    return t, a * t, (a if rueda else 2.5 * mu * G * c) * t, rueda


def simular(theta, mu, R, L, pasos_por_periodo, amort=0.5):
    """(tiempo, velocidad, giro·R, fracción del tiempo resbalando) al recorrer L desde el reposo, por unidad de masa."""
    s, c = math.sin(theta), math.cos(theta)
    d0 = HUNDIMIENTO * R
    k = G * c / d0                                             # rigidez normal / masa
    kt = 2 / 7 * k
    dt = 2 * math.pi / math.sqrt(k) / pasos_por_periodo
    cn, ct = 2 * amort * math.sqrt(k), 2 * amort * math.sqrt(kt * 2 / 7)
    x = v = w = xi = t = 0.0                                   # w = velocidad de giro por R
    y, vy = -d0, 0.0
    resb = pasos = 0
    while x < L:
        pen = -y
        N = max(0.0, k * pen - cn * vy) if pen > 0 else 0.0
        vt = v - w                                             # deslizamiento en el contacto
        xi += vt * dt
        T = -(kt * xi + ct * vt)
        if abs(T) > mu * N:
            T = math.copysign(mu * N, T)
            xi = -(T + ct * vt) / kt
            resb += 1
        v += (G * s + T) * dt
        w += -2.5 * T * dt
        vy += (N - G * c) * dt
        x_prev, x = x, x + v * dt
        y += vy * dt
        t += dt
        pasos += 1
    exceso = (x - L) / (x - x_prev) * dt if x > x_prev else 0.0
    return t - exceso, v - (G * s + T) * exceso, w + 2.5 * T * exceso, resb / pasos
