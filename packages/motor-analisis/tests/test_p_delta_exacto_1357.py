"""#1357: 1/(1 − Q) de A.6.2 contra la solución exacta de la columna con carga axial.

Referencia: columna de entrepiso con extremos sin giro (vigas rígidas), ecuación diferencial EI·y'''' + P·y'' = 0. Con
u = (h/2)·√(P/EI) y Q = P·h²/(12·EI) = u²/3: deriva exacta/lineal = 3(tan u − u)/u³; momento exacto/lineal = tan(u)/u.
El método de la norma ignora la curvatura de la columna (P-δ): aquí queda medido cuánto."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.sismo3d import factor_p_delta


def _exacta(q):
    u = math.sqrt(3 * q)
    return 3 * (math.tan(u) - u) / u ** 3, math.tan(u) / u


def test_la_referencia_cumple_la_ecuacion_diferencial():
    """Se integra la columna numéricamente (sin la fórmula) y se compara."""
    q, n = 0.25, 4000
    p, h = 12 * q, 1.0                                   # EI = h = 1
    # y'' = −M, M = M0 − V·x − P·y con y'(0) = 0; M0 se halla para y'(1) = 0
    def tira(m0, v):
        y = th = 0.0
        dx = h / n
        def f(x, y, th):
            return th, m0 - v * x - p * y
        for i in range(n):
            x = i * dx
            a = f(x, y, th); b = f(x + dx / 2, y + dx / 2 * a[0], th + dx / 2 * a[1])
            c = f(x + dx / 2, y + dx / 2 * b[0], th + dx / 2 * b[1]); d = f(x + dx, y + dx * c[0], th + dx * c[1])
            y += dx / 6 * (a[0] + 2 * b[0] + 2 * c[0] + d[0]); th += dx / 6 * (a[1] + 2 * b[1] + 2 * c[1] + d[1])
        return y, th
    y0, t0 = tira(0.0, 1.0)
    y1, t1 = tira(1.0, 1.0)
    m0 = -t0 / (t1 - t0)
    y = y0 + m0 * (y1 - y0)
    deriva, momento = _exacta(q)
    assert y * 12 == pytest.approx(deriva, rel=1e-6)      # lineal: V·h³/(12·EI)
    assert m0 * 2 == pytest.approx(momento, rel=1e-6)     # lineal: V·h/2


@pytest.mark.parametrize("q,error_deriva,error_momento", [(0.101, -0.0227, -0.0023), (0.2, -0.0509, -0.0106), (0.3, -0.0880, -0.0281)])
def test_error_del_factor_de_la_norma(q, error_deriva, error_momento):
    deriva, momento = _exacta(q)
    f = factor_p_delta(q)
    assert f / deriva - 1 == pytest.approx(error_deriva, abs=1e-4)      # negativo: del lado inseguro
    assert f / momento - 1 == pytest.approx(error_momento, abs=1e-4)


def test_por_debajo_de_010_la_norma_desprecia_la_amplificacion_y_sobre_030_no_da_factor():
    deriva, momento = _exacta(0.10)
    assert factor_p_delta(0.10) == 1.0
    assert 1.12 < deriva < 1.14 and 1.11 < momento < 1.13
    assert factor_p_delta(0.3001) is None                 # lejos de la carga crítica exacta, Q = (π/2)²/3 = 0,82
