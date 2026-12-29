"""#1086: un intervalo de presión imposible se rechaza; #703: los supuestos no citan el RAS derogado como vigente."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudRed, red_permanente_contrato
from src.contrato_periodo import SolicitudPeriodo


def _red(**k):
    return SolicitudRed(nodos=[dict(id="R", cota_m=0.0, carga_fija_m=20.0), dict(id="N", cota_m=0.0, demanda_m3s=0.01)],
                        tramos=[dict(id="p", desde="R", hasta="N", longitud_m=100.0, diametro_m=0.1, c_hw=130.0)], **k)


def test_minima_mayor_que_maxima():
    with pytest.raises(ValidationError, match="mayor que presion_max_m"):
        _red(presion_min_m=30.0, presion_max_m=10.0)
    assert issubclass(SolicitudPeriodo, SolicitudRed)
    _red(presion_min_m=10.0, presion_max_m=10.0)


def test_norma_vigente():
    r = red_permanente_contrato(_red(presion_min_m=10.0, presion_max_m=30.0))
    assert "0330" in r.referencia_normativa and "Título B" not in " ".join(r.supuestos) + r.referencia_normativa
