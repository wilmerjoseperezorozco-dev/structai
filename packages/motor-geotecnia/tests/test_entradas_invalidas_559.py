"""Boussinesq devolvía NaN o infinito con una presión inválida (#695)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import esfuerzos as e  # noqa: E402


@pytest.mark.parametrize("q", [float("nan"), float("inf"), -1.0, True])
def test_presion_invalida(q):
    for f in (e.esfuerzo_boussinesq_esquina_rect, e.esfuerzo_boussinesq_centro_rect):
        with pytest.raises(ValueError):
            f(q, 2.0, 2.0, 2.0)


def test_presion_nula_y_valor_conocido():
    assert e.esfuerzo_boussinesq_esquina_rect(0.0, 2.0, 2.0, 2.0) == 0.0
    assert e.esfuerzo_boussinesq_esquina_rect(100.0, 2.0, 2.0, 2.0) == pytest.approx(17.52, abs=0.02)      # Newmark, m = n = 1: I = 0,1752
