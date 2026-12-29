"""#593: 1 no es True en una regla; #559: dominios de Hazen-Williams y del balance de agua."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import math

import pytest

from contrato_motor.abstencion import _norm
from contrato_motor.balance_hidrico import falta_agua
from contrato_motor.hazen_williams import perdida_m


def test_booleano_no_es_uno():
    assert _norm(True) != _norm(1) and _norm(False) != _norm(0) and _norm(True) == _norm(True)


@pytest.mark.parametrize("a", [(-0.01, 100, 130, 0.1), (0.01, -1, 130, 0.1), (0.01, 100, 0, 0.1), (0.01, 100, 130, 0), (math.nan, 100, 130, 0.1)])
def test_hazen_williams_fuera_de_dominio(a):
    with pytest.raises(ValueError):
        perdida_m(*a)


@pytest.mark.parametrize("a", [(1, 10, math.nan), (1, 10, 1000, math.nan), (1, 10, 1000, 0)])
def test_falta_agua_con_datos_malos(a):
    with pytest.raises(ValueError):
        falta_agua(*a)
