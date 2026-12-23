"""#779 (peralte máximo por tipo de vía) y #780 (un 0 explícito no es «no informado»)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.diseno_geometrico import ManualINVIAS2008, MotorValidacion, ParametrosDiseno, TipoVia, Topografia
from src.schemas import DisenoGeometricoRequest


def _v(tipo=TipoVia.TERCIARIA, **k):
    p = ParametrosDiseno(tipo_via=tipo, velocidad_diseno=40, topografia=Topografia.PLANO, volumen_transito=200, **k)
    return MotorValidacion(ManualINVIAS2008()).validar(p)


@pytest.mark.parametrize("tipo, peralte, cumple", [
    (TipoVia.TERCIARIA, 6.0, True), (TipoVia.TERCIARIA, 7.0, False), (TipoVia.SECUNDARIA, 7.0, True),
    (TipoVia.SECUNDARIA, 8.0, True), (TipoVia.SECUNDARIA, 8.1, False), (TipoVia.TERCIARIA, -1.0, False)])
def test_peralte_maximo_por_tipo_de_via(tipo, peralte, cumple):
    assert _v(tipo, peralte=peralte).cumple is cumple


@pytest.mark.parametrize("campo", ["radio_curva", "ancho_carril", "bombeo"])
def test_cero_explicito_no_pasa(campo):
    assert _v(**{campo: 0.0}).cumple is False


@pytest.mark.parametrize("campo, valor", [("radio_curva", 0), ("ancho_carril", 0), ("peralte", -1), ("bombeo", -2)])
def test_el_contrato_rechaza_valores_imposibles(campo, valor):
    with pytest.raises(ValidationError):
        DisenoGeometricoRequest(tipo_via="terciaria", velocidad_diseno=40, topografia="plano", volumen_transito=200, **{campo: valor})
