"""#741: la profundidad del 10 % es semejante a cualquier escala de planta."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest

from src.sondeos import FRACCION_ESFUERZO, profundidad_10pct, razon_boussinesq_centro


@pytest.mark.parametrize("b", [1e-4, 0.01, 1.0, 10.0, 40.0])
def test_semejanza_y_residuo(b):
    z = profundidad_10pct(b, b)
    assert z / b == pytest.approx(profundidad_10pct(10.0, 10.0) / 10.0, rel=1e-6)
    assert razon_boussinesq_centro(b, b, z) == pytest.approx(FRACCION_ESFUERZO, rel=1e-6)
