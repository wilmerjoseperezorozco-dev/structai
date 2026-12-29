"""True no es un edificio de un piso (#785)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import categoria as c  # noqa: E402


@pytest.mark.parametrize("v", [True, False, 0, 2.0])
def test_niveles_invalidos(v):
    with pytest.raises(ValueError):
        c.por_niveles(v)
    with pytest.raises(ValueError):
        c.categoria(v, 800.0)


@pytest.mark.parametrize("n, cat", [(3, "baja"), (4, "media"), (10, "media"), (11, "alta"), (20, "alta"), (21, "especial")])
def test_cortes_de_la_tabla(n, cat):
    assert c.por_niveles(n) == cat


def test_carga_booleana():
    with pytest.raises(ValueError):
        c.por_carga(True)
