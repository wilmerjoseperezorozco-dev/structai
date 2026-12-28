"""Un booleano no es una dimensión, una carga ni un material (#719)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import familias, optimo, secciones  # noqa: E402

MALOS = [True, float("nan"), float("inf")]


@pytest.mark.parametrize("v", MALOS)
def test_secciones_demanda_y_materiales_rechazan(v):
    for f in (lambda: secciones.rectangular(v, 300.0), lambda: secciones.tubo_circular(200.0, v), lambda: familias.euler_kN(1e12, v, 3000.0),
              lambda: optimo.demanda("concreto", v, 10.0), lambda: optimo.demanda("concreto", 10.0, v), lambda: optimo.Materiales(fc=v),
              lambda: familias.guadua_modificada("diez_anos", ch_pct=v)):
        with pytest.raises(ValueError):
            f()


def test_los_enteros_siguen_valiendo():
    assert secciones.rectangular(300, 300).area == 90000
    assert optimo.demanda("concreto", 100, 50)[0] == pytest.approx(200.0)
