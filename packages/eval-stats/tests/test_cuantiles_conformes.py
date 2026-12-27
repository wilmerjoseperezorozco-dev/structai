"""Cuantiles conformes, con y sin pesos (#1566)."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from estadistica import cuantiles_conformes


def test_diecinueve_residuos_usan_los_extremos_y_dieciocho_no_alcanzan():
    assert cuantiles_conformes(range(19)) == (0.0, 18.0)
    assert cuantiles_conformes(range(18)) is None
    assert cuantiles_conformes([]) is None


def test_rangos_exactos_con_99():
    # (99 + 1)·0,95 = 95: el quinto por cada lado.
    assert cuantiles_conformes(range(1, 100)) == (5.0, 95.0)


def test_peso_cero_equivale_a_quitar_el_residuo():
    r = np.random.default_rng(1).normal(size=40)
    assert cuantiles_conformes(np.r_[r, 99, -99], pesos=np.r_[np.ones(40), 0, 0]) == cuantiles_conformes(r)


def test_peso_dos_equivale_a_repetir_y_el_signo_es_simetrico():
    r = np.random.default_rng(2).normal(size=60)
    assert cuantiles_conformes(r, pesos=np.full(60, 2.0)) == cuantiles_conformes(np.repeat(r, 2))
    a, b = cuantiles_conformes(r)
    assert cuantiles_conformes(-r) == (-b, -a)


@pytest.mark.parametrize("malo", [dict(residuos=[1, float("nan")]), dict(residuos=[1, float("inf")]),
                                  dict(residuos=[1, 2], pesos=[1]), dict(residuos=[1, 2], pesos=[1, -1]),
                                  dict(residuos=[1, 2], nivel=1.0)])
def test_rechaza_entradas_imposibles(malo):
    with pytest.raises(ValueError):
        cuantiles_conformes(**malo)


def test_cubre_al_menos_el_nominal_con_muestras_chicas_y_asimetricas():
    """Verificación contra simulación, no contra sí misma (R21): exponencial, n = 25, 4.000 repeticiones."""
    rng = np.random.default_rng(3)
    dentro = 0
    for _ in range(4000):
        x = rng.exponential(size=26)
        a, b = cuantiles_conformes(x[:25])
        dentro += a <= x[25] <= b
    assert 0.90 <= dentro / 4000 <= 0.95
