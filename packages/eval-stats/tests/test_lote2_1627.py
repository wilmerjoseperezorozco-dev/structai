"""#872: etiquetas mezcladas y datos sin variación; #1568: estación sin cauce cerca."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "hidro"))

import pytest

from cuencas_nacionales import ubicar
from src.estadistica import bootstrap_por_cluster


def test_etiquetas_de_dos_tipos():
    with pytest.raises(ValueError, match="mezclan"):
        bootstrap_por_cluster([0.0, 1.0], [1, "1"], n_remuestreos=50)


@pytest.mark.parametrize("v", [0.0, 1.0])
def test_sin_variacion_no_es_fiable(v):
    r = bootstrap_por_cluster([v] * 60, list(range(60)), n_remuestreos=50)
    assert r["fiable"] is False and "iguales" in r["advertencia"]


def test_ubicar_sin_candidato():
    assert ubicar([5.0, 9.0], [99.0, 99.0]) is None and ubicar([0.0, 9.0], [0.1, 99.0]) is None
    assert ubicar([5.0, 9.0], [99.0, 0.1]) == 1
