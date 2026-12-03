"""La curva de interacción de columna no sobrestima φMn por interpolación (#455).

Criterio preregistrado en #455: |φMn,curva − φMn,exacto| ≤ 0,1 % del máximo de la curva y nunca más de +0,05 % por
encima. "Exacto" es la raíz de φPn(c) = Pu con la misma física por filas. Donde el salto del bloque (−0,85f'c·As al
alcanzar una fila) da varias raíces, se toma el menor M (conservador) y se descartan los falsos ceros del salto.
La medición completa (200 secciones × 25 niveles de Pu, semillas 9001 y 9002) está en el issue; aquí va una muestra.
"""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest
from scipy.optimize import brentq

from src.columna import (EPS_TRACCION, PHI_COMPRESION, PHI_TRACCION, SeccionColumna, curva, mn_a,
                         phi_mn_a)
from src.viga import AREA_MM2, beta1


def _exacto(h, b, n, dia, est, rec, fc, fy, pu, con_phi=True, fyf=1.0):
    sec = SeccionColumna(h, b, n, dia, est, rec)
    a1 = AREA_MM2[dia]
    ys = np.linspace(sec.d_borde, h - sec.d_borde, n)
    idx = np.arange(n)
    asf = np.where((idx == 0) | (idx == n - 1), n * a1, 2 * a1)
    fye, b1 = fy * fyf, beta1(fc)
    eps_c = 0.002 if fy == 420 else fy / 2e5      # C.10.3.3 escrito aparte, sin la función del motor (#457)

    def ev(c):
        c = np.atleast_1d(np.asarray(c, dtype=float))
        fs = np.clip(2e5 * 0.003 * (c[:, None] - ys[None, :]) / c[:, None], -fye, fye)
        a = np.minimum(b1 * c, h)
        f = asf * (fs - 0.85 * fc * (ys[None, :] < a[:, None]))
        cc = 0.85 * fc * b * a
        p = (cc + f.sum(1)) / 1e3
        m = (cc * (h / 2 - a / 2) + (f * (h / 2 - ys[None, :])).sum(1)) / 1e6
        et = 0.003 * (ys[-1] - c) / c
        ph = (np.clip(PHI_COMPRESION + (PHI_TRACCION - PHI_COMPRESION) * (et - eps_c)
                      / (EPS_TRACCION - eps_c), PHI_COMPRESION, PHI_TRACCION) if con_phi else np.ones_like(c))
        return ph * p, ph * m

    # Malla geométrica en todo el rango (paso relativo 3,5e-4) más ambos lados de cada salto del bloque (c = y/β1). La malla
    # lineal anterior de h a 1000h tenía pasos de 0,05h y podía saltarse una raíz cerca de un salto (#455, residuo nominal).
    saltos = np.concatenate([ys / b1 * (1 - 1e-9), ys / b1 * (1 + 1e-9)])
    cs = np.unique(np.concatenate([np.geomspace(1e-6 * h, 1e3 * h, 60000), saltos]))
    g = ev(cs)[0] - pu
    ms = []
    for i in np.where(np.sign(g[:-1]) * np.sign(g[1:]) <= 0)[0]:
        r = cs[i] if g[i] == 0 else brentq(lambda c: float(ev(c)[0][0]) - pu, cs[i], cs[i + 1], xtol=1e-12 * h)
        pr, mr = ev(r)
        if abs(float(pr[0]) - pu) <= 1e-6 * max(abs(pu), 1.0):
            ms.append(float(mr[0]))
    return min(ms) if ms else None


def _secciones(semilla, n):
    rnd = random.Random(semilla)
    for _ in range(n):
        yield (float(rnd.choice([250, 300, 400, 500, 600, 800, 1000])), float(rnd.choice([250, 300, 400, 500, 600, 800])),
               rnd.randint(2, 6), rnd.choice(["5", "6", "7", "8"]), "3", 40.0, float(rnd.choice([21, 24.5, 28, 35, 42])),
               float(rnd.choice([420, 420, 280, 520])))


@pytest.mark.parametrize("semilla", [455_001, 455_002])
def test_curva_de_diseno_igual_a_la_raiz_exacta(semilla):
    for args in _secciones(semilla, 12):
        cv = curva(*args)
        for f in np.linspace(0.02, 0.99, 12):
            pu = cv.Pf[0] + f * (cv.p_max_phi - cv.Pf[0])
            m = _exacto(*args, pu)
            if m is None:
                continue
            e = (phi_mn_a(cv, pu) - m) / cv.Mf.max()
            assert abs(e) <= 1e-3 and e <= 5e-4, (args, f, e)


def test_curva_nominal_de_mpr_igual_a_la_raiz_exacta():
    for args in _secciones(455_003, 12):
        cv = curva(*args, 1.25, False)
        for f in np.linspace(0.02, 0.98, 8):
            pu = cv.p_min + f * (cv.po - cv.p_min)
            m = _exacto(*args, pu, con_phi=False, fyf=1.25)
            if m is None:
                continue
            e = (mn_a(cv, pu) - m) / cv.M_n.max()
            assert abs(e) <= 1e-3 and e <= 5e-4, (args, f, e)


def test_curva_con_p_estrictamente_creciente():
    for args in _secciones(455_004, 30):
        for cv in (curva(*args), curva(*args, 1.25, False)):
            assert np.all(np.diff(cv.Pf) > 0) and np.all(np.diff(cv.P_n) > 0)
