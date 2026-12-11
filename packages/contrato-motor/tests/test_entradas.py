"""contrato_motor.entradas (auditoría #933): magnitudes reales, finitas y nunca booleanas."""
import math
import os
import sys

import numpy as np
import pytest
from pydantic import BaseModel, Field, ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from contrato_motor.entradas import EnteroEstricto, MagnitudFinita, es_magnitud, exigir_magnitud  # noqa: E402

NAN, INF = math.nan, math.inf


@pytest.mark.parametrize("v", [0, 1, -2, 1.5, np.float64(2.5), np.int64(3)])
def test_es_magnitud_acepta_reales_finitos(v):
    assert es_magnitud(v)


@pytest.mark.parametrize("v", [True, False, NAN, INF, -INF, "1", None, [1.0], np.bool_(True), complex(1, 0)])
def test_es_magnitud_rechaza_lo_demas(v):
    assert not es_magnitud(v)


def test_exigir_magnitud_fronteras():
    assert exigir_magnitud(0.0, "x", minimo=0.0, minimo_incluido=True) == 0.0
    with pytest.raises(ValueError, match="> 0"):
        exigir_magnitud(0.0, "x", minimo=0.0)
    assert exigir_magnitud(1.0, "x", maximo=1.0) == 1.0
    with pytest.raises(ValueError, match="< 1"):
        exigir_magnitud(1.0, "x", maximo=1.0, maximo_incluido=False)
    with pytest.raises(ValueError, match="no booleano"):
        exigir_magnitud(True, "x")
    with pytest.raises(ValueError, match="finito"):
        exigir_magnitud(INF, "x", referencia="NSR-10")


class _M(BaseModel):
    x: MagnitudFinita = Field(..., ge=0)
    n: EnteroEstricto = Field(1, ge=1)


def test_contrato_acepta_enteros_y_reales_json():
    assert _M.model_validate_json('{"x": 5, "n": 3}').x == 5.0
    assert _M(x=2.5).x == 2.5


@pytest.mark.parametrize("cuerpo", ['{"x": true}', '{"x": Infinity}', '{"x": NaN}', '{"x": 1, "n": true}',
                                    '{"x": "5"}'])
def test_contrato_rechaza_bool_infinito_nan_y_texto(cuerpo):
    with pytest.raises(ValidationError):
        _M.model_validate_json(cuerpo)


@pytest.mark.parametrize("v", [True, INF, NAN])
def test_contrato_rechaza_en_python(v):
    with pytest.raises(ValidationError):
        _M(x=v)
