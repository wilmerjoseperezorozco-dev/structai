"""True == 1 en Python: calificaba «baja» una vivienda sin evaluar (#692)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pydantic import ValidationError  # noqa: E402
from src import checklist as c  # noqa: E402
from src.schemas import EvaluacionVulnerabilidadRequest  # noqa: E402


@pytest.mark.parametrize("v", [True, False, 0, 4, 1.0, "1", None])
def test_nivel_invalido(v):
    r = {k: 1 for k in c.CRITERIOS_POR_ID}
    c.evaluar_vulnerabilidad(r)
    primero = next(iter(r))
    with pytest.raises(ValueError):
        c.evaluar_vulnerabilidad({**r, primero: v})


def test_la_solicitud_tampoco_convierte():
    with pytest.raises(ValidationError):
        EvaluacionVulnerabilidadRequest(respuestas={"a": True})
