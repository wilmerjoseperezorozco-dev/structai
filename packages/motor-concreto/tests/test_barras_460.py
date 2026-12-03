"""Barras #9 a #18 (Tabla C.3.5.3-2) y sus reglas por tamaño (#460, F1). Parámetros cotejados con el PDF oficial."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import columna_biaxial as cb
from src.viga import AREA_MM2, DIAMETRO_MM, admite_traslapo, estribo_minimo_columna, factor_doblado


def test_tabla_c_3_5_3_2():
    assert {k: DIAMETRO_MM[k] for k in ("9", "10", "11", "14", "18")} == {
        "9": 28.7, "10": 32.3, "11": 35.8, "14": 43.0, "18": 57.3}
    # Áreas de la tabla (mm²): 645, 819, 1006, 1452, 2581. El motor usa πd²/4; la diferencia es solo de redondeo.
    for k, a in {"9": 645, "10": 819, "11": 1006, "14": 1452, "18": 2581}.items():
        assert AREA_MM2[k] == pytest.approx(a, rel=0.01)


def test_barras_existentes_no_cambian():
    assert {k: DIAMETRO_MM[k] for k in "345678"} == {"3": 9.5, "4": 12.7, "5": 15.9, "6": 19.1, "7": 22.2, "8": 25.4}


@pytest.mark.parametrize("dia,f", [("3", 6), ("8", 6), ("9", 8), ("10", 8), ("11", 8), ("14", 10), ("18", 10)])
def test_doblado_tabla_c_7_2(dia, f):
    assert factor_doblado(dia) == f


@pytest.mark.parametrize("dia,e", [("5", "3"), ("8", "3"), ("10", "3"), ("11", "4"), ("14", "4"), ("18", "4")])
def test_estribo_minimo_c_7_10_5_1(dia, e):
    assert estribo_minimo_columna(dia) == e


@pytest.mark.parametrize("dia,ok", [("8", True), ("11", True), ("14", False), ("18", False)])
def test_traslapo_c_12_14_2_1(dia, ok):
    assert admite_traslapo(dia) is ok


def test_barra_desconocida():
    with pytest.raises(ValueError, match="C.3.5.3-2"):
        factor_doblado("12")


def _sol(barra, estribo, **kw):
    return cb.SolicitudColumnaBiaxial(b_mm=600, h_mm=600, barras_cara_b=3, barras_cara_h=3, barra=barra, estribo=estribo,
                                      fc_mpa=28, fy_mpa=420,
                                      combinaciones=[{"pu_kn": 2000, "mux_kn_m": 200, "muy_kn_m": 100}], **kw)


def test_biaxial_rechaza_estribo_3_con_barra_11():
    with pytest.raises(ValidationError, match="C.7.10.5.1"):
        _sol("11", "3")
    _sol("10", "3")       # #10 con estribo #3 sí se permite


@pytest.mark.parametrize("barra", ["14", "18"])
def test_biaxial_avisa_traslapo_sin_marcar_borde(barra):
    r = cb.columna_biaxial(_sol(barra, "4"))
    assert any("C.12.14.2.1" in a for a in r.advertencias)
    sin_nota = [a for a in r.advertencias if "C.12.14.2.1" not in a]
    assert r.valor is not None and r.en_borde_dominio == bool(sin_nota)


def test_biaxial_barra_11_sin_aviso_de_traslapo():
    r = cb.columna_biaxial(_sol("11", "4"))
    assert not any("C.12.14.2.1" in a for a in r.advertencias)
