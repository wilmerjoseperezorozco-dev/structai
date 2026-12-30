"""Balance de información: la fórmula contra una simulación independiente y sus casos límite."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "hidro"))

import balance_informacion as bi  # noqa: E402


def test_en_los_casos_minimos_la_ganancia_es_cero():
    assert bi.casos_minimos(0.05) == pytest.approx(19)
    assert bi.ganancia_esperada(0.05, 19) == pytest.approx(0)
    assert bi.ganancia_esperada(0, 100) == pytest.approx(-0.01)


def test_confiabilidad_condicional():
    assert bi.confiabilidad_condicional(0.8, 0) == pytest.approx(0.8)
    assert bi.confiabilidad_condicional(0.8, 0.8) == 0      # redundante: lo que queda es solo error
    assert bi.confiabilidad_condicional(1, 0.9) == pytest.approx(1)


@pytest.mark.parametrize("beta", [0.0, 0.3])
def test_formula_contra_simulacion(beta):
    rng, n, g = np.random.default_rng(7), 60, []
    for _ in range(600):
        a, p = rng.normal(size=(2, n + 1000))
        y = a + beta * p + rng.normal(size=n + 1000)
        g.append(bi.agregar(a, p, y, np.arange(n), np.arange(n, n + 1000))[1])
    r2 = beta**2 / (1 + beta**2)
    assert np.mean(g) == pytest.approx(bi.ganancia_esperada(r2, n), abs=0.008)


@pytest.mark.parametrize("f, args", [(bi.ganancia_esperada, (1.0, 10)), (bi.ganancia_esperada, (0.1, 0)), (bi.casos_minimos, (0,)),
                                     (bi.confiabilidad_condicional, (0, 0.1)), (bi.ganancia_esperada, (float("nan"), 10))])
def test_rechaza_entradas_imposibles(f, args):
    with pytest.raises(ValueError):
        f(*args)
