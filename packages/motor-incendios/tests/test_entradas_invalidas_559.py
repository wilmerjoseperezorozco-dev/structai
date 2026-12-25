"""Una curva con dos valores para el mismo caudal no es una curva (#978)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.bombas import Bomba  # noqa: E402

BASE = dict(id="b", q_nominal_lpm=1000.0, p_nominal_kpa=700.0, curva_kpa=((0.0, 800.0), (1000.0, 700.0), (1500.0, 500.0)),
            npshr_m=((0.0, 2.0), (1500.0, 4.0)), eficiencia=((0.0, 0.1), (1500.0, 0.7)), largo_m=1.0, ancho_m=1.0, costo=1.0)


@pytest.mark.parametrize("cambio", [
    dict(curva_kpa=((0.0, 700.0), (0.0, 800.0), (1500.0, 500.0))), dict(eficiencia=((0.0, 0.1), (900.0, 0.5), (900.0, 0.7))),
    dict(eficiencia=((0.0, 0.1), (900.0, 1.2))), dict(eficiencia=((0.0, -0.1), (900.0, 0.7))), dict(npshr_m=((0.0, float("nan")), (900.0, 3.0))),
    dict(q_nominal_lpm=0.0), dict(p_nominal_kpa=-1.0),
])
def test_catalogo_fuera_de_dominio(cambio):
    Bomba(**BASE)
    with pytest.raises(ValueError):
        Bomba(**{**BASE, **cambio})
