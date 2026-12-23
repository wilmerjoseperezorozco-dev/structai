import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from types import SimpleNamespace

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from src import optimizacion as op
from src.riesgo import perdida_anual_esperada


def _modelo(B):
    return op._Modelo(["x"], [(0, 0, 0)], np.array([1.0]), np.array([1.0]), np.array([1e15]), csr_matrix([[1.0]]), [0.0], [B])


def test_presupuesto_sin_tolerancia_relativa_749():
    m = _modelo(1e14)
    assert op._factible(m, np.array([1e14])) and not op._factible(m, np.array([1e14 + 1000.0]))


@pytest.mark.parametrize("status, inviable", [(2, True), (4, False), (1, False)])
def test_fallo_del_optimizador_no_es_inviabilidad_733(monkeypatch, status, inviable):
    monkeypatch.setattr(op, "milp", lambda *a, **k: SimpleNamespace(status=status, x=None, fun=None, message="prueba"))
    v, cota = op._heuristica(_modelo(10.0), [], 10.0)
    assert v is None and (cota is None) is inviable


@pytest.mark.parametrize("t", [float("nan"), float("inf")])
def test_tasa_no_finita_702(t):
    with pytest.raises(ValueError, match="finitas"):
        perdida_anual_esperada([(0.1, t), (0.2, 0.01)], [], [])
