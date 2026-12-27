"""Estimador corregido de #307: contra probabilidades exactas y contra un método que no usa FORM."""
import os
import sys

import numpy as np
import pytest
from scipy.stats import norm

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts", "memorias_sinteticas"))
import estimador_f3b2 as e  # noqa: E402

P = dict(techo=8.0, n=40_000, n_rep=80_000, cov_max=0.10)


def _plano(j, b, dim=4):
    return lambda u: b - u[:, j]


def _no(g):
    return np.zeros(4), False


def test_dos_modos_exacto():
    """Falla si u0 > 4 o u1 > 4,2: Pf = 1 − Φ(4)Φ(4,2). Centrando en un solo modo se perdería el otro."""
    a, b = _plano(0, 4.0), _plano(1, 4.2)
    r = e.beta_elemento([lambda u: np.minimum(a(u), b(u)), a, b], 4, _no, np.random.default_rng(1), **P)
    pf = norm.sf(4) + norm.sf(4.2) - norm.sf(4) * norm.sf(4.2)
    assert r["beta"] == pytest.approx(-norm.ppf(pf), abs=0.01)
    assert r["form"] and r["cov"] < 0.03 and len(r["centros"]) == 2


def test_mezcla_insesgada_con_un_centro_inutil():
    c = [np.array([5.0, 0, 0, 0]), np.array([0, -3.0, 0, 0])]
    pf, _ = e.mezcla(_plano(0, 5.0), c, 100_000, np.random.default_rng(2))
    assert pf == pytest.approx(norm.sf(5), rel=0.05)


def test_direccional_exacto():
    pf, cov = e.direccional(_plano(2, 5.0), 4, 60_000, np.random.default_rng(3))
    assert pf == pytest.approx(norm.sf(5), rel=4 * cov) and cov < 0.05


def test_falla_en_la_mediana():
    r = e.beta_elemento([_plano(0, -1.0)], 4, _no, np.random.default_rng(4), **P)
    assert r["beta"] == pytest.approx(-1.0, abs=0.03)


def test_sobre_el_techo_no_se_muestrea():
    r = e.beta_elemento([_plano(0, 9.0)], 4, _no, np.random.default_rng(5), **P)
    assert r["techo"] and r["beta"] == 8.0 and r["form"]


def test_form_normal_que_converge_no_se_reemplaza():
    u = np.array([4.0, 0, 0, 0])
    r = e.beta_elemento([_plano(0, 4.0)], 4, lambda g: (u, True), np.random.default_rng(6), **P)
    assert r["centros"][0] is u and r["beta"] == pytest.approx(4.0, abs=0.01)


def test_puerta_q3():
    import verificar_columnas_307 as v
    f = [{"beta": 5.0, "beta_direccional": 5.05}] * 96
    assert v.puerta(f + [{"beta": 5.0, "beta_direccional": None}] * 4)["cumple"]
    assert not v.puerta(f + [{"beta": 5.0, "beta_direccional": 5.2}] * 6)["cumple"]
    assert not v.puerta(f[:50])["cumple"]                      # muestra insuficiente


def test_columna_corregida_contra_direccional():
    """Columna con falla axial o de flexión: g como en la F3b, pero con Mn(P) de una elipse."""
    import confiabilidad_f3b as b

    def ax(x):
        return 1 - x["thS"] * (x["D"] * 0.38 + x["L"] * 0.12) / (0.75 * x["fc"] + 0.25 * x["fy"])

    def g(x):
        r = 1 - ax(x)
        mn = x["thR_col"] * 0.8 * np.sqrt(np.maximum(1 - r ** 2, 1e-12))
        return np.where(r < 1, np.minimum(1 - x["thS"] * (x["D"] * 0.05 + x["L"] * 0.02) / mn, ax(x)), ax(x) - 1)
    g.modos = (g, ax)
    var = b.VARIANTES["alta"]
    r = b._beta_elemento_2(g, var, np.random.default_rng(1))
    pf, cov = e.direccional(lambda u: g(b._x_de_u(var, u)), 7, 60_000, np.random.default_rng(2))
    assert not r["impreciso"] and r["beta"] == pytest.approx(-norm.ppf(pf), abs=0.06)


def test_punto_bueno_apenas_sobre_el_techo_no_se_descarta():
    """Un modo que no converge deja un punto inútil dentro del techo; el del otro modo está en 8,03. Antes se perdía."""
    falso, bueno = np.array([0, 4.9, 0, 0]), np.array([8.03, 0, 0, 0])
    g, otro = _plano(0, 8.03), _plano(1, 30.0)
    e_form = lambda f: (bueno, True) if f is g else (falso, True)  # noqa: E731
    r = e.beta_elemento([g, otro], 4, e_form, np.random.default_rng(7), **{**P, "techo": 8.0})
    assert not r["impreciso"] and r["beta"] == 8.0 and len(r["centros"]) == 2
