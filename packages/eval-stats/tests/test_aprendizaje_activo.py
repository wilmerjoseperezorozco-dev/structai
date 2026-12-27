"""Kriging con aprendizaje activo (#307): se compara con respuestas exactas y con Monte Carlo directo, no consigo mismo."""
import math
import os
import sys

import numpy as np
import pytest
from scipy.stats import norm

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts", "memorias_sinteticas"))
import aprendizaje_activo as ak  # noqa: E402


def cuatro_ramas(u):
    a, b = u[:, 0], u[:, 1]
    q = 3 + 0.1 * (a - b) ** 2
    r = 7 / math.sqrt(2)
    return np.min([q - (a + b) / math.sqrt(2), q + (a + b) / math.sqrt(2), a - b + r, b - a + r], axis=0)


def test_cuatro_ramas_como_monte_carlo():
    """Cuatro zonas de falla separadas: el caso donde FORM solo ve una."""
    pob = np.random.default_rng(1).standard_normal((20_000, 2))
    real = float((cuatro_ramas(pob) < 0).mean())
    r = ak.estimar(cuatro_ramas, pob, np.ones(len(pob)), n_inicial=12, max_llamadas=250, rng=np.random.default_rng(2))
    assert r.convergio and r.llamadas < 250
    assert r.pf == pytest.approx(real, rel=0.01)


def test_plano_exacto_con_importancia():
    """g lineal en 6 variables: beta exacto = 5; imposible de ver con Monte Carlo directo de este tamaño."""
    d = np.arange(1, 7) / np.linalg.norm(np.arange(1, 7))
    u0 = 5 * d
    z = np.random.default_rng(3).standard_normal((10_000, 6))
    w = np.exp(-z @ u0 - 0.5 * u0 @ u0)
    r = ak.estimar(lambda u: 5 - u @ d, u0 + z, w, n_inicial=12, max_llamadas=200, rng=np.random.default_rng(4))
    assert r.convergio
    assert r.beta == pytest.approx(5.0, abs=0.03)
    assert r.pf == pytest.approx(norm.cdf(-5), rel=0.15)


def test_sin_converger_no_hay_numero():
    pob = np.random.default_rng(5).standard_normal((20_000, 2))
    r = ak.estimar(cuatro_ramas, pob, np.ones(len(pob)), n_inicial=5, max_llamadas=8, rng=np.random.default_rng(6))
    assert not r.convergio and r.pf is None and r.beta is None


def test_sin_fallas_no_es_probabilidad_cero():
    pob = np.random.default_rng(7).standard_normal((500, 2))
    r = ak.estimar(lambda u: 50 + u[:, 0], pob, np.ones(500), n_inicial=5, max_llamadas=50, rng=np.random.default_rng(8))
    assert r.pf is None and not r.convergio


def test_no_finito_se_rechaza():
    pob = np.random.default_rng(9).standard_normal((100, 2))
    with pytest.raises(ValueError):
        ak.estimar(lambda u: np.full(len(u), np.nan), pob, np.ones(100), n_inicial=5, max_llamadas=20, rng=np.random.default_rng(0))


def test_gradiente_del_kriging():
    rng = np.random.default_rng(10)
    x = rng.standard_normal((15, 3))
    km = ak.Kriging(x, np.sin(x[:, 0]) + x[:, 1] ** 2)
    t = np.array([0.4, 0.7, 1.1])
    _, g = km._nlml(t)
    num = [(km._nlml(t + h)[0] - km._nlml(t - h)[0]) / 2e-5 for h in 1e-5 * np.eye(3)]
    assert g == pytest.approx(num, rel=1e-4)


def test_costo_de_equilibrio():
    assert ak.costo_de_equilibrio(1.0, 3.0, 1000, 0) == pytest.approx(0.002)
    assert ak.costo_de_equilibrio(1.0, 3.0, 10, 20) is None
    assert ak.costo_de_equilibrio(3.0, 1.0, 1000, 0) == 0.0


def test_form_amortiguado_exacto_en_plano():
    d = np.array([0.6, 0.8, 0.0])
    u, ok, _ = ak.form_amortiguado(lambda x: 7 - 2 * x @ d, 3)
    assert ok and u == pytest.approx(3.5 * d, abs=1e-6)


def test_form_amortiguado_dos_modos():
    """Si basta un modo, halla el más cercano. Si deben darse los dos, la arista lo frena: no declara convergencia y termina."""
    u, ok, _ = ak.form_amortiguado(lambda x: np.minimum(4 - x[:, 0], 3 - x[:, 1]), 2)
    assert ok and u == pytest.approx([0.0, 3.0], abs=1e-6)
    _, ok, n = ak.form_amortiguado(lambda x: np.maximum(4 - x[:, 0], 3 - x[:, 1]), 2)
    assert not ok and n < 500


def test_form_amortiguado_no_inventa_si_g_es_constante():
    u, ok, _ = ak.form_amortiguado(lambda x: np.ones(len(x)), 2)
    assert not ok and not u.any()
