"""#1525: el conteo mundial de M ≥ 7 de 2026 y la medida de acierto de un mapa."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from contrato_motor.ritmo_sismico import fraccion_capturada, rango_normal_anual  # noqa: E402


def test_historia_constante_equivale_a_poisson():
    # Poisson de media 10: percentiles 2,5 y 97,5 = 4 y 17 (tablas)
    assert rango_normal_anual([10] * 20, 1.0) == (4, 17)


def test_mas_variacion_entre_anios_ensancha_el_rango():
    a, b = rango_normal_anual([10] * 20, 1.0), rango_normal_anual([2, 18] * 10, 1.0)
    assert b[0] < a[0] and b[1] > a[1]


def test_medio_anio_no_se_compara_con_un_anio_completo():
    assert rango_normal_anual([20] * 20, 0.5) == rango_normal_anual([10] * 20, 1.0)


@pytest.mark.parametrize("h,e", [([10] * 9, 1.0), ([10] * 20, 0), ([10] * 20, 1.1), ([0] * 20, 1.0), ([-1] + [10] * 20, 1.0)])
def test_rechaza_historia_corta_o_imposible(h, e):
    with pytest.raises(ValueError):
        rango_normal_anual(h, e)


def test_fraccion_capturada():
    act = [5, 0, 0, 9, 0, 0, 0, 0, 0, 1]
    assert fraccion_capturada(act, [3, 3, 0, 9], 0.2) == 0.75
    assert fraccion_capturada(act, [1], 1.0) == 1.0
    for c, f in (([], 0.2), ([3], 0.0), ([3], 0.05)):
        with pytest.raises(ValueError):
            fraccion_capturada(act, c, f)
