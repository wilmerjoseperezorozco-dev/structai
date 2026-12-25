"""Un booleano no es una magnitud (#740); exigir_meta sigue siendo un sí o no."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pydantic import BaseModel, ValidationError  # noqa: E402
from src import schemas as s  # noqa: E402

ENTRADAS = [s.CoeficienteTipologia, s.Edificacion, s.Escombrera, s.PlantaCandidata, s.Costos]


@pytest.mark.parametrize("modelo", ENTRADAS)
@pytest.mark.parametrize("v", [True, float("nan"), float("inf")])
def test_cada_magnitud_rechaza_lo_que_no_es_un_numero(modelo: type[BaseModel], v):
    numericos = [n for n, f in modelo.model_fields.items() if "float" in str(f.annotation) or "int" in str(f.annotation)]
    assert numericos
    with pytest.raises(ValidationError) as e:
        modelo.model_validate({n: v for n in numericos})
    con_error = {x["loc"][0] for x in e.value.errors() if x["type"] != "missing"}
    assert con_error == set(numericos)
