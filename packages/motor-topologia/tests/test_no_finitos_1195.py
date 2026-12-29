"""#1195: un ancho, un área o una carga no finitos se rechazan en vez de dar VERIFICADO."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import math

import pytest

from src.puntal_tensor import Apoyo, Barra, ModeloPuntalTensor


def _modelo(ancho=300.0, area=None, carga=-100.0, placa=300.0):
    return ModeloPuntalTensor(
        nodos={"A": (0.0, 0.0), "B": (2.0, 0.0), "C": (1.0, 1.0)},
        barras=(Barra("A", "C", "puntal", ancho, 300.0), Barra("B", "C", "puntal", 300.0, 300.0), Barra("A", "B", "tensor", area_acero_mm2=area)),
        cargas={"C": (0.0, carga)}, apoyos={"A": Apoyo("fijo", 300.0), "B": Apoyo("rodillo", placa)}, espesor_mm=300.0, fc_mpa=28.0)


@pytest.mark.parametrize("campo", ["ancho", "area", "carga", "placa"])
@pytest.mark.parametrize("malo", [math.inf, math.nan])
def test_rechaza_no_finitos(campo, malo):
    _modelo()
    with pytest.raises(ValueError):
        _modelo(**{campo: malo})
