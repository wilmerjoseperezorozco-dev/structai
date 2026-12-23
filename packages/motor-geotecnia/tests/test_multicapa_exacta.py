"""Consolidación de dos capas contra la solución exacta (#1357, regla R21).

La referencia es la serie de autofunciones del problema de dos capas con drenaje en ambos bordes: no usa nodos ni pasos de
tiempo, así que no comparte nada con las diferencias finitas del motor.
"""
import itertools
import math
import os
import sys

import numpy as np
import pytest
from scipy.optimize import brentq

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.multicapa import consolidacion_multicapa  # noqa: E402


def grado_exacto(h1, h2, c1, c2, m1, m2, d1, d2, tiempos):
    k1, k2, r1, r2 = c1 * m1, c2 * m2, math.sqrt(c1), math.sqrt(c2)

    def flujo(b):
        return (k1 * b / r1 * math.cos(b * h1 / r1) * math.sin(b * h2 / r2)
                + k2 * b / r2 * math.sin(b * h1 / r1) * math.cos(b * h2 / r2))

    malla = np.linspace(1e-9, 250 * math.pi / (h1 / r1 + h2 / r2), 60001)
    v = [flujo(x) for x in malla]
    raices = [brentq(flujo, a, b, xtol=1e-14) for a, b, x, y in zip(malla[1:], malla[2:], v[1:], v[2:]) if x * y < 0]
    queda, total = [0.0] * len(tiempos), m1 * d1 * h1 + m2 * d2 * h2
    for b in raices:
        p, q = b / r1, b / r2
        A, B = math.sin(q * h2), math.sin(p * h1)
        i1, i2 = A * (1 - math.cos(p * h1)) / p, B * (1 - math.cos(q * h2)) / q
        norma = (m1 * A * A * (h1 / 2 - math.sin(2 * p * h1) / 4 / p) + m2 * B * B * (h2 / 2 - math.sin(2 * q * h2) / 4 / q))
        if norma < 1e-300:
            continue
        a = (m1 * d1 * i1 + m2 * d2 * i2) / norma
        for i, t in enumerate(tiempos):
            queda[i] += a * (m1 * i1 + m2 * i2) * math.exp(-b * b * t)
    return [1 - x / total for x in queda]


def test_la_referencia_da_terzaghi_con_dos_capas_iguales():
    # Tv = 0,197 ↔ U = 50 %; H de drenaje = 5 m, cv = 0,01 m²/día.
    assert grado_exacto(3.7, 6.3, 1e-2, 1e-2, 1e-4, 1e-4, 100, 100, [0.197 * 25 / 1e-2])[0] == pytest.approx(0.50, abs=0.002)


@pytest.mark.parametrize("nodos, tolerancia", [(4, 0.06), (20, 0.02), (50, 0.006)])
def test_grado_de_consolidacion_nunca_por_encima_del_exacto(nodos, tolerancia):
    for h, c, mr, d in itertools.product((0.1037, 0.4871, 0.8931), (1.13, 87.3), (0.1, 10), (1, 0.2)):
        h1, h2, c1, c2 = 10 * h, 10 * (1 - h), 1e-2, 1e-2 * c
        ts = [min(h1 * h1 / c1, h2 * h2 / c2) * x for x in (0.02, 0.1, 0.5, 2)]
        r = consolidacion_multicapa(
            [dict(espesor_m=h1, cv_m2_dia=c1, mv_kpa_inv=1e-4, delta_sigma_kpa=100),
             dict(espesor_m=h2, cv_m2_dia=c2, mv_kpa_inv=1e-4 * mr, delta_sigma_kpa=100 * d)],
            tiempos_dias=ts, drenaje_superior=True, drenaje_inferior=True, nodos_por_capa=nodos)
        for motor, exacto in zip(r["grado"], grado_exacto(h1, h2, c1, c2, 1e-4, 1e-4 * mr, 100, 100 * d, ts)):
            assert -tolerancia <= motor - exacto <= 1e-3, (nodos, h, c, mr, d)  # por debajo: el asentamiento no se adelanta
