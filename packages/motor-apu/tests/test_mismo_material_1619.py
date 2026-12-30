"""#1619: partir el mismo material en varias líneas bajaba la incertidumbre del precio."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.engine import MotorAPU
from src.models import AIU, MaterialItem, UnidadMedida


def _banda(codigos, cantidad=100.0):
    mats = [MaterialItem(c, "Acero", UnidadMedida.KG, cantidad / len(codigos), 1000.0, desperdicio=0.0, variacion_precio=0.10, variacion_cant=0.0) for c in codigos]
    return MotorAPU()._monte_carlo(mats, [], [], AIU())


@pytest.mark.parametrize("n", [4, 100])
def test_partir_la_misma_compra_no_cambia_la_banda(n):
    assert _banda(["ACE"] * n) == pytest.approx(_banda(["ACE"]), rel=1e-9)


def test_materiales_distintos_si_se_compensan():
    assert _banda(["A", "B", "C", "D"])[1] == pytest.approx(_banda(["A"])[1] / 2, rel=0.05)


def test_sin_codigo_cada_linea_varia_aparte():
    assert _banda(["", "", "", ""])[1] == pytest.approx(_banda(["A"])[1] / 2, rel=0.05)
