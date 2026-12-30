"""Lote 11 de la auditoría (#559): la fila de velocidad dice lo mismo que el veredicto global."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import DisenoGeometricoRequest, validar_diseno_geometrico  # noqa: E402


def _v(v, tpd=1000):
    return validar_diseno_geometrico(DisenoGeometricoRequest(tipo_via="primaria", velocidad_diseno=v, topografia="plano", volumen_transito=tpd))


@pytest.mark.parametrize("v,cumple", [(30, True), (35, False), (40, True), (120, True)])
def test_velocidad_multiplo_de_diez(v, cumple):
    r = _v(v)
    fila = next(f for f in r["restricciones_aplicadas"] if f["nombre"] == "Velocidad de diseño")
    assert fila["cumple"] is cumple
    assert next(x for k, x in r["resultados"].items() if "velocidad" in k)["valor"]["cumple"] is cumple
    assert cumple or r["cumple"] is False


def test_el_tpd_no_es_negativo():
    with pytest.raises(ValueError):
        _v(80, -100)
