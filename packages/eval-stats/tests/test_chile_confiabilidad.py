"""Prueba de Chile: la fórmula exacta contra simulación, la cresta contra su definición y los criterios congelados."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "hidro"))

import chile_confiabilidad as cc  # noqa: E402
import chile_exploratorio as ce  # noqa: E402


@pytest.mark.parametrize("beta", [0.0, 1.0])
def test_formula_exacta_con_quince_casos(beta):
    rng, n, e1, e2 = np.random.default_rng(3), 15, 0.0, 0.0
    for _ in range(4000):
        a, p = rng.normal(size=(2, n + 200))
        y = a + beta * p + rng.normal(size=n + 200)
        for X, i in ((np.column_stack([np.ones(n + 200), a]), 1), (np.column_stack([np.ones(n + 200), a, p]), 2)):
            e = ((y[n:] - X[n:] @ cc.ajustar(X[:n], y[:n])) ** 2).mean()
            e1, e2 = (e1 + e, e2) if i == 1 else (e1, e2 + e)
    assert 1 - e2 / e1 == pytest.approx(cc.ganancia_exacta(beta**2 / (1 + beta**2), n), abs=0.015)


def test_cresta_elige_el_castigo_de_menor_error_dejando_uno_afuera():
    rng = np.random.default_rng(5)
    x = rng.normal(size=20)
    x -= x.mean()
    X, y = np.column_stack([np.ones(20), rng.normal(size=20), x]), rng.normal(size=20)
    s, errores = (x**2).sum(), {}
    for c in (0, 0.1, 0.3, 1, 3, 10, 100, 1e6):
        fuera = [np.arange(20) != i for i in range(20)]
        errores[c] = sum((y[i] - X[i] @ cc.ajustar(X[m], y[m], c * s)) ** 2 for i, m in enumerate(fuera))
    assert cc.cresta(X, y) == pytest.approx(cc.ajustar(X, y, min(errores, key=errores.get) * s), abs=1e-6)


def _por_n(desvio=0.01, superior=-0.01, peor=0.0):
    v = {"ic95": [-1.0, superior]}
    return {n: {"desvio_medio_formula": desvio, "desvio_medio_constante": 0.3, "previa_menos": dict.fromkeys(cc.RIVALES, v), "versiones": {"x": {"ic95": [-1.0, peor]}}} for n in cc.TAMANOS}


def test_criterios_congelados():
    assert cc.veredictos(_por_n()) == dict.fromkeys(("H1", "H2", "H3"), "CONFIRMADA")
    assert cc.veredictos(_por_n(desvio=0.07))["H1"] == "NO_CONFIRMADA"
    assert cc.veredictos(_por_n(superior=0.0))["H2"] == "NO_CONFIRMADA"
    assert cc.veredictos(_por_n(peor=-0.051))["H3"] == "NO_CONFIRMADA"
    assert cc.veredictos({n: {} for n in cc.TAMANOS})["H2"] == "NO_EVALUABLE"


def test_error_con_la_confiabilidad_pedida():
    rng = np.random.default_rng(1)
    x = rng.normal(size=20_000)
    assert np.corrcoef(x, ce.con_error(x, 0.3, rng.normal(size=20_000)))[0, 1] ** 2 == pytest.approx(0.3, abs=0.02)


def test_formula_rechaza_muestras_imposibles():
    with pytest.raises(ValueError):
        cc.ganancia_exacta(0.5, 4)
