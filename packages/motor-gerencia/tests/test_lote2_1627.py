"""#1244: TIR modificada sin desborde; #886: pronósticos dentro de su dominio."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from types import SimpleNamespace as N

import pytest

from src.economia import _tirm
from src.ml_engine import forecast_kpis, predict_completion_date


def test_tirm_corta_igual_a_la_formula_y_larga_sin_desbordar():
    f = [-1000.0, 500.0, 400.0, 300.0]
    directa = ((500 * 1.12**2 + 400 * 1.12 + 300) / 1000) ** (1 / 3) - 1
    assert _tirm(f, 0.12, 0.10) == pytest.approx(directa, rel=1e-12)
    larga = _tirm([-1000.0, 500.0] + [0.0] * 599, 10.0, 0.1)
    assert 0 < larga < 10


def _serie(qpi, spi):
    return [N(cpi=1.0, spi=s, qpi=q, ppi=1.0, pv=1.0) for q, s in zip(qpi, spi)]


def test_qpi_no_pasa_de_uno_ni_se_esconde_un_deterioro():
    r = forecast_kpis(_serie([0.90, 0.95, 1.0], [0.9, 0.6, 0.3]))
    assert max(r["qpi"]) == 1.0 and r["spi"] == [0.0, 0.0, 0.0]


def test_meses_restantes_nunca_negativos():
    r = predict_completion_date(_serie([1.0] * 8, [3.0] * 8), 12)
    assert r["months_remaining_revised"] == 0.0 and "debió terminar" in r["nota_indice_spi"]
