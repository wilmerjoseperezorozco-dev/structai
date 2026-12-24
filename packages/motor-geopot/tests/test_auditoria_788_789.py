"""#789 (óptimo Proctor extrapolado), #788 (corte directo sin esfuerzo normal) y #1007 (cilindros no físicos)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import ProctorRequest, analizar_proctor
from src.resistencia_corte import SolicitudCorteDirecto
from src.schemas import CilindroInput

RAMA = [(8, 1.80), (10, 1.90), (12, 1.99)]                       # aún creciente: el vértice caía en w = 29 %, 2,351 g/cm³


@pytest.mark.parametrize("campo, cumple", [(1.70, False), (1.95, None)])
def test_rama_creciente_no_define_optimo(campo, cumple):
    r = analizar_proctor(ProctorRequest(id_muestra="m", puntos=RAMA, densidad_campo_gcm3=campo, porcentaje_minimo=95))
    assert r["optimo"]["maximo_definido"] is False and r["optimo"]["rdmax_gcm3"] == 1.99 and r["optimo"]["wopt_%"] == 12
    assert "advertencia" in r["optimo"] and r["verificacion_campo"]["cumple"] is cumple


def test_curva_con_maximo_no_cambia():
    r = analizar_proctor(ProctorRequest(id_muestra="m", puntos=[(8, 1.80), (10, 1.90), (12, 1.88), (14, 1.78)], densidad_campo_gcm3=1.90, porcentaje_minimo=95))
    assert r["optimo"]["maximo_definido"] and 10 < r["optimo"]["wopt_%"] < 12 and r["verificacion_campo"]["cumple"] is True


def test_corte_directo_exige_un_esfuerzo_normal():
    with pytest.raises(ValidationError, match="esfuerzo normal"):
        SolicitudCorteDirecto(probetas=[{"sigma_normal_kpa": 0, "tau_pico_kpa": 0}], cohesion_nula=True)


@pytest.mark.parametrize("campo, valor", [("edad_dias", 0), ("diametro_mm", 0), ("diametro_mm", -150), ("carga_kN", -1)])
def test_cilindro_no_fisico(campo, valor):
    d = dict(id_cilindro="c", edad_dias=28, diametro_mm=150, carga_kN=400, fecha_colada="2026-11-01", fecha_ensayo="2026-11-29")
    CilindroInput(**d)
    with pytest.raises(ValidationError):
        CilindroInput(**{**d, campo: valor})
