"""Lote 17 (#688): una cantidad negativa, infinita o booleana no entra en el presupuesto."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.catalogue import get_apu  # noqa: E402
from src.engine import MotorAPU  # noqa: E402


@pytest.mark.parametrize("cant", [-1.0, float("nan"), float("inf"), True, "3"])
def test_cantidad_no_valida(cant):
    with pytest.raises(ValueError, match="Cantidad"):
        MotorAPU().calcular_capitulo("c", "cap", [{"apu": get_apu("C.COL.40X30"), "cantidad": cant, "actividad": "a"}])


def test_cero_sigue_valiendo():
    c = MotorAPU().calcular_capitulo("c", "cap", [{"apu": get_apu("C.COL.40X30"), "cantidad": 0, "actividad": "a"}])
    assert c["subtotal_det"] == 0
