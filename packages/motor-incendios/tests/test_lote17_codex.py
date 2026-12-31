"""Lote 17 (#336): un tanque con dimensiones imposibles se rechaza."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import bombas as b  # noqa: E402

OK = dict(altura_util_max_m=2.5, altura_no_util_m=0.3, borde_libre_m=0.3, relacion_lados=2.0, fuente="ilustrativo")


@pytest.mark.parametrize("k", [dict(altura_util_max_m=-2.5), dict(altura_util_max_m=float("inf")), dict(relacion_lados=0), dict(borde_libre_m=-0.1),
                               dict(altura_no_util_m=float("nan"))])
def test_geometria_invalida(k):
    with pytest.raises(ValueError):
        b.GeometriaTanque(**{**OK, **k})


@pytest.mark.parametrize("v", [0, -66, float("nan"), float("inf")])
def test_volumen_invalido(v):
    with pytest.raises(ValueError, match="volumen"):
        b.dimensionar_tanque(v, b.GeometriaTanque(**OK))
