import math

import pytest

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from estadistica import holm, mcnemar_exacto, resumen


def test_infinito_no_es_observacion():
    assert resumen([1.0, math.nan])["n_faltantes"] == 1
    with pytest.raises(ValueError, match="infinitos"):
        resumen([1.0, math.inf])


def test_p_fuera_de_rango_y_clasificador_no_binario():
    with pytest.raises(ValueError, match="entre 0 y 1"):
        holm([-0.1, 0.01])
    with pytest.raises(ValueError, match="0 o 1"):
        mcnemar_exacto([0, 2], [1, 0])
