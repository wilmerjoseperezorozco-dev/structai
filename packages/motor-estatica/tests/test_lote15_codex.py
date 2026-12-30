"""Lote 15 (#1245): el cierre en el espacio no depende del origen ni de puntos sin carga."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from src.equilibrio3d import equilibrio_3d, v3  # noqa: E402

CERO = np.zeros(3)


@pytest.mark.parametrize("dx", [0.0, 1e4, 1e8])
def test_un_par_sin_equilibrar_no_cierra_en_ningun_origen(dx):
    par = [(v3(dx, 0), v3(0, 100), CERO), (v3(dx + 1, 0), v3(0, -100), CERO)]
    assert equilibrio_3d(par).cierra is False
    assert equilibrio_3d(par + [(v3(1e9, 0), CERO, CERO)]).cierra is False
    assert equilibrio_3d(par + [(v3(dx, 0), CERO, np.array([0, 0, 100.0]))]).cierra is True


def test_sin_acciones_cierra():
    assert equilibrio_3d([]).cierra is True and equilibrio_3d([(v3(5, 5), CERO, CERO)]).cierra is True
