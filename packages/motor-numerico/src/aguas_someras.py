"""Rotura de presa en un canal rectangular, horizontal y sin fricción: dos familias y una misma solución exacta.

- Volúmenes finitos: flujo HLL (Harten, Lax y van Leer), primer orden, Courant 0,45. Conserva la masa a redondeo.
- Sin malla: partículas suavizadas (SPH) de aguas someras, con longitud de suavizado variable y viscosidad artificial.
- Exacta: Stoker (1957) con agua abajo y Ritter (1892) con lecho seco.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

G = 9.80665


def _salto_velocidad(hm: float, hr: float) -> float:
    """Rankine–Hugoniot sin restar láminas: con hm → hr tiende a √(g·hr) en vez de dividir por cero (#1631)."""
    return math.sqrt(G * hm * (hm + hr) / (2 * hr))


def exacta(x, t, hl, hr):
    """(h, u) en x medido desde la presa. Ritter si hr = 0; Stoker si no."""
    x = np.asarray(x, float)
    cl = math.sqrt(G * hl)
    if hr <= 0:
        h = np.where(x <= -cl * t, hl, np.where(x >= 2 * cl * t, 0.0, (2 * cl - x / t) ** 2 / (9 * G)))
        u = np.where((x <= -cl * t) | (x >= 2 * cl * t), 0.0, 2 / 3 * (cl + x / t))
        return h, u
    def salto(h):
        return 2 * (cl - math.sqrt(G * h)) - (h - hr) * math.sqrt(G / 2 * (h + hr) / (h * hr))
    hm = brentq(salto, hr, hl, xtol=1e-14)
    um, cm = 2 * (cl - math.sqrt(G * hm)), math.sqrt(G * hm)
    s = _salto_velocidad(hm, hr)
    aban = (2 * cl - x / t) ** 2 / (9 * G)
    h = np.where(x <= -cl * t, hl, np.where(x <= (um - cm) * t, aban, np.where(x <= s * t, hm, hr)))
    u = np.where(x <= -cl * t, 0.0, np.where(x <= (um - cm) * t, 2 / 3 * (cl + x / t), np.where(x <= s * t, um, 0.0)))
    return h, u


def velocidad_frente(hl, hr) -> float:
    if hr <= 0:
        return 2 * math.sqrt(G * hl)
    cl = math.sqrt(G * hl)
    hm = brentq(lambda h: 2 * (cl - math.sqrt(G * h)) - (h - hr) * math.sqrt(G / 2 * (h + hr) / (h * hr)), hr, hl, xtol=1e-14)
    return _salto_velocidad(hm, hr)


def volumenes(hl, hr, L, t_fin, n):
    """(x, h, error relativo de masa) con n celdas en [−L/2, L/2]."""
    dx = L / n
    x = -L / 2 + dx * (np.arange(n) + 0.5)
    h = np.where(x < 0, hl, hr).astype(float)
    q = np.zeros(n)
    m0, t = h.sum(), 0.0
    while t < t_fin - 1e-14:
        H, Q = np.r_[h[0], h, h[-1]], np.r_[q[0], q, q[-1]]
        U = np.where(H > 1e-10, Q / np.maximum(H, 1e-10), 0.0)
        c = np.sqrt(G * H)
        a, b = slice(None, -1), slice(1, None)
        sl, sr = np.minimum(U[a] - c[a], U[b] - c[b]), np.maximum(U[a] + c[a], U[b] + c[b])
        sl = np.where(H[a] <= 1e-10, U[b] - 2 * c[b], sl)
        sr = np.where(H[b] <= 1e-10, U[a] + 2 * c[a], sr)
        dt = min(0.45 * dx / max(np.abs(sl).max(), np.abs(sr).max()), t_fin - t)
        F1, F2 = Q, Q * U + G * H ** 2 / 2
        den = np.where(sr - sl > 1e-14, sr - sl, 1.0)
        def fl(f, w):
            m = (sr * f[a] - sl * f[b] + sl * sr * (w[b] - w[a])) / den
            return np.where(sl >= 0, f[a], np.where(sr <= 0, f[b], m))
        f1, f2 = fl(F1, H), fl(F2, Q)
        h = np.maximum(h - dt / dx * (f1[1:] - f1[:-1]), 0.0)
        q = q - dt / dx * (f2[1:] - f2[:-1])
        t += dt
    return x, h, abs(h.sum() / m0 - 1)


def particulas(hl, hr, L, t_fin, n):
    """(x, h) de las partículas; n = número aproximado de partículas. Las de los extremos quedan quietas."""
    V = (hl + hr) * L / 2 / n
    izq = np.arange(-L / 2 + V / hl / 2, 0, V / hl)
    der = np.arange(V / hr / 2, L / 2, V / hr) if hr > 0 else np.array([])
    x = np.r_[izq - (izq[-1] + V / hl / 2), der]
    N = len(x)
    v = np.zeros(N)
    h = np.r_[np.full(len(izq), hl), np.full(len(der), hr)].astype(float)
    fijas = np.zeros(N, bool)
    fijas[:4] = True
    if hr > 0:
        fijas[-4:] = True
    h_ini, K = h.copy(), 14
    LMAX = 6 * V / (0.05 * hl)

    def nucleo(r, l):                                             # B-spline cúbico 1D: (W, |dW/dr|)
        s = r / l
        w = np.where(s < 1, 2 / 3 - s ** 2 + s ** 3 / 2, np.where(s < 2, (2 - s) ** 3 / 6, 0.0)) / l
        d = np.where(s < 1, 2 * s - 1.5 * s ** 2, np.where(s < 2, (2 - s) ** 2 / 2, 0.0)) / l ** 2
        return w, d

    def altura(x, h):
        for _ in range(3):
            l = np.minimum(1.3 * V / np.maximum(h, 1e-9), LMAX)
            s = V * nucleo(np.zeros(N), l)[0]
            for k in range(1, K):
                r = np.abs(x[k:] - x[:-k])
                s[k:] += V * nucleo(r, l[k:])[0]
                s[:-k] += V * nucleo(r, l[:-k])[0]
            h = np.where(fijas, h_ini, 0.5 * (h + s))
        return h, np.minimum(1.3 * V / np.maximum(h, 1e-9), LMAX)

    def acel(x, v, h, l):
        a, c = np.zeros(N), np.sqrt(G * h)
        for k in range(1, K):
            dx = x[k:] - x[:-k]
            r = np.abs(dx)
            g = 0.5 * (nucleo(r, l[k:])[1] + nucleo(r, l[:-k])[1]) * np.sign(dx)     # positivo: la de la derecha empuja a la izquierda
            dv = v[k:] - v[:-k]
            lm, hm = 0.5 * (l[k:] + l[:-k]), 0.5 * (h[k:] + h[:-k])
            mu = np.where(dv * dx < 0, lm * dv * dx / (dx ** 2 + 0.01 * lm ** 2), 0.0)
            f = V * (G + -0.5 * (c[k:] + c[:-k]) * mu / np.maximum(hm, 1e-9)) * g
            a[k:] += f
            a[:-k] -= f
        a[fijas] = 0
        return a

    t = 0.0
    h, l = altura(x, h)
    a = acel(x, v, h, l)
    while t < t_fin - 1e-14:
        dt = min(0.25 * float((l / (np.sqrt(G * h) + np.abs(v) + 1e-9)).min()), t_fin - t)
        v += a * dt / 2
        x = x + v * dt
        h, l = altura(x, h)
        a = acel(x, v, h, l)
        v += a * dt / 2
        t += dt
    return x, h
