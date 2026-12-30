"""Lote 17 (#490): una relación ancho-espesor o una sección imposible no pasa como compacta."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dataclasses import replace  # noqa: E402

from src import familias, secciones  # noqa: E402

S = secciones.tubo_circular(100.0, 6.0)


@pytest.mark.parametrize("dt", [-1.0, 0.0, float("nan"), True])
def test_relacion_invalida(dt):
    with pytest.raises(ValueError):
        familias.acero_laminado(S, "tubo_circular", {"D/t": dt}, 250.0, 1.0, 3000.0)


def test_relacion_que_falta_y_seccion_sin_area():
    with pytest.raises(ValueError, match="falta la relación"):
        familias.acero_laminado(S, "tubo_circular", {"pared": 16.0}, 250.0, 1.0, 3000.0)
    with pytest.raises(ValueError):
        familias.acero_laminado(replace(S, area=-S.area), "tubo_circular", {"D/t": 16.7}, 250.0, 1.0, 3000.0)
