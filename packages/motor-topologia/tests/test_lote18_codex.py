"""Lote 18 (#1195: apoyos insuficientes en SIMP)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import simp  # noqa: E402


def _p(fijos, cargas=((2 * 9 * 9 + 1, -1.0),)):
    return simp.Problema(nelx=20, nely=8, fraccion_volumen=0.5, penalizacion=3.0, radio_filtro=2.0, filtro="sensibilidad", cargas=cargas,
                         gdl_fijos=fijos, max_iteraciones=2)


@pytest.mark.parametrize("fijos", [(0, 1), (0, 2, 4), (1, 3, 2 * 21 * 9 - 1), (0, 1, 2)[:2]])
def test_mecanismos_se_rechazan(fijos):
    with pytest.raises(ValueError, match="inestable"):
        _p(fijos)


@pytest.mark.parametrize("fijos", [(0, 1, 2 * 21 * 9 - 1), (0, 1, 2), tuple(range(18))])
def test_apoyos_suficientes(fijos):
    assert simp.optimizar(_p(fijos)).cumplimiento < 1e4
