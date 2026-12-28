"""#1357: golpe de ariete con fricción contra otro método: malla escalonada en el espacio y Runge–Kutta 4 en el tiempo,
sin recorrer características en el interior. Decide la carga máxima en la válvula."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src.ariete import simular_ariete

G = 9.80665


def _referencia(L, D, a, f, q0, hr, tc, tf, n=200):
    area = math.pi * D * D / 4
    dx, r, hf = L / n, f / (2 * D * area), f * L * q0 * q0 / (2 * G * D * area ** 2)
    cv, b = q0 * q0 / (hr - hf), a / (G * area)
    c1, c2 = a * a / (G * area * dx), G * area / dx
    h, q = hr - hf * (np.arange(n) + 0.5) / n, np.full(n, q0)       # H en centros; Q en la cara izquierda de cada celda

    def derivada(t, h, q):
        tau = max(0.0, 1 - t / tc)
        c = tau * tau * cv
        qv = 0.5 * (-b * c + math.sqrt((b * c) ** 2 + 4 * c * (h[-1] + b * q[-1]))) if c else 0.0
        dq = np.empty(n)
        dq[1:], dq[0] = -c2 * (h[1:] - h[:-1]), -2 * c2 * (h[0] - hr)
        return -c1 * (np.append(q[1:], qv) - q), dq - r * q * np.abs(q)

    pasos = math.ceil(tf * 2 * a / dx)
    dt, hmax = tf / pasos, hr - hf
    for i in range(pasos):
        t = i * dt
        k1 = derivada(t, h, q)
        k2 = derivada(t + dt / 2, h + dt / 2 * k1[0], q + dt / 2 * k1[1])
        k3 = derivada(t + dt / 2, h + dt / 2 * k2[0], q + dt / 2 * k2[1])
        k4 = derivada(t + dt, h + dt * k3[0], q + dt * k3[1])
        h = h + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        q = q + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        hmax = max(hmax, float(h[-1]))
    return hmax


# (f, L, D): la pérdida por fricción va de 0,03 a 18 veces la sobrepresión de Joukowsky (153 m)
@pytest.mark.parametrize("f,L,D", [(0.02, 1000, 0.5), (0.03, 5000, 0.3), (0.04, 10000, 0.2), (0.05, 20000, 0.1), (0.08, 30000, 0.1)])
@pytest.mark.parametrize("cierre", [0.5, 2.0])                       # en múltiplos de 2L/a
def test_pico_con_friccion_contra_otro_metodo(f, L, D, cierre):
    a, v = 1000.0, 1.5
    q0, hf = v * math.pi * D * D / 4, f * L / D * v * v / (2 * G)
    hr, tc, tf = hf + 150.0, cierre * 2 * L / a, 8 * L / a
    ref = _referencia(L, D, a, f, q0, hr, tc, tf)
    kw = dict(longitud_m=L, diametro_m=D, celeridad_ms=a, f_darcy=f, caudal_m3s=q0, carga_embalse_m=hr, t_cierre_s=tc,
              t_fin_s=tf, detener_en_cavitacion=False)
    subida = ref - (hr - hf)
    for tramos, tol in ((10, 0.015), (50, 0.003)):
        pico = simular_ariete(**kw, n_tramos=tramos)["valvula"]["h_max_m"] - (hr - hf)
        assert -0.003 * subida < pico - ref + (hr - hf) < tol * subida
