"""C.21.1.4.2 (#474): f'c ≥ 21 MPa en DMO y DES. Criterios preregistrados en el issue antes de implementar.

1. Con f'c ≥ 21 MPa el resultado no cambia (la verificación solo rechaza).
2. Con f'c < 21 MPa en DMO o DES: diseno_viga.disenar y columna.disenar_columna levantan ValueError, y el contrato
   (SolicitudViga/ColumnaConcreto) lo convierte en error de validación (422 en la API), citando C.21.1.4.2.
3. DMI no cambia: f'c entre 17 y 21 MPa sigue permitido (mínimo de C.1.1.1).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.columna import disenar_columna
from src.contrato_elementos import SolicitudColumnaConcreto, SolicitudVigaConcreto, demanda_columna, demanda_viga, viga_contrato
from src.diseno_viga import disenar
from src.viga import FC_MIN_DMO_DES_MPA, Materiales, verificar_fc_capacidad

from test_contrato_elementos import COLUMNA, VIGA

NUDO = dict(interior=True, suma_mnb_kn_m=150.0)


def _viga(nivel, fc):
    d = {**VIGA, "nivel": nivel, "materiales": {**VIGA["materiales"], "fc_mpa": fc}}
    if nivel == "DES":                                  # #559 D-04: columnas obligatorias en DES
        d.update(columna_c1_mm=500.0, columna_c2_mm=500.0)
    return d


def _columna(nivel, fc):
    d = {**COLUMNA, "nivel": nivel, "materiales": {**COLUMNA["materiales"], "fc_mpa": fc}}
    if nivel == "DES":
        d["nudo"] = NUDO
    return d


def test_minimo_es_21_mpa_c_21_1_4_2():
    assert FC_MIN_DMO_DES_MPA == 21.0


@pytest.mark.parametrize("nivel", ["DMO", "DES"])
@pytest.mark.parametrize("fc", [17.0, 17.5, 20.9])
def test_funcion_rechaza_fc_bajo_en_dmo_y_des_c_21_1_4_2(nivel, fc):
    with pytest.raises(ValueError, match=r"C\.21\.1\.4\.2"):
        verificar_fc_capacidad(fc, nivel)


@pytest.mark.parametrize("nivel,fc", [("DMI", 17.0), ("DMI", 17.5), ("DMO", 21.0), ("DES", 21.0), ("DES", 28.0)])
def test_funcion_acepta_dmi_y_fc_de_21_o_mas(nivel, fc):
    verificar_fc_capacidad(fc, nivel)


@pytest.mark.parametrize("nivel", ["DMO", "DES"])
def test_disenar_viga_rechaza_fc_bajo_c_21_1_4_2(nivel):
    s = SolicitudVigaConcreto(**_viga("DMI", 17.5))
    with pytest.raises(ValueError, match=r"C\.21\.1\.4\.2"):
        disenar(s.b_mm, s.h_mm, demanda_viga(s.demanda), nivel, Materiales(fc=17.5, fy=420, fyt=420))


@pytest.mark.parametrize("nivel", ["DMO", "DES"])
def test_disenar_columna_rechaza_fc_bajo_c_21_1_4_2(nivel):
    s = SolicitudColumnaConcreto(**_columna("DMI", 17.5))
    with pytest.raises(ValueError, match=r"C\.21\.1\.4\.2"):
        disenar_columna(s.h_mm, s.b_mm, demanda_columna(s), nivel, Materiales(fc=17.5, fy=420, fyt=420), mnb_int=150.0)


@pytest.mark.parametrize("nivel", ["DMO", "DES"])
def test_contrato_viga_rechaza_fc_bajo_c_21_1_4_2(nivel):
    with pytest.raises(ValidationError, match=r"C\.21\.1\.4\.2"):
        SolicitudVigaConcreto(**_viga(nivel, 17.5))


@pytest.mark.parametrize("nivel", ["DMO", "DES"])
def test_contrato_columna_rechaza_fc_bajo_c_21_1_4_2(nivel):
    with pytest.raises(ValidationError, match=r"C\.21\.1\.4\.2"):
        SolicitudColumnaConcreto(**_columna(nivel, 17.5))


def test_dmi_con_17_5_mpa_sigue_disenando():
    r = viga_contrato(SolicitudVigaConcreto(**_viga("DMI", 17.5)))
    assert r is not None


@pytest.mark.parametrize("nivel", ["DMO", "DES"])
def test_contrato_acepta_21_mpa(nivel):
    SolicitudVigaConcreto(**_viga(nivel, 21.0))
    SolicitudColumnaConcreto(**_columna(nivel, 21.0))


@pytest.mark.parametrize("nivel", [None, "DMI", "DMO", "DES"])
def test_menos_de_17_mpa_se_rechaza_con_cualquier_nivel_c_1_1_1(nivel):
    """#480: C.1.1.1 fija 17 MPa como mínimo del concreto estructural."""
    with pytest.raises(ValueError, match=r"C\.1\.1\.1"):
        verificar_fc_capacidad(14.0, nivel)
    verificar_fc_capacidad(17.0, "DMI")


def test_disenar_viga_dmi_rechaza_14_mpa_c_1_1_1():
    s = SolicitudVigaConcreto(**_viga("DMI", 17.5))
    with pytest.raises(ValueError, match=r"C\.1\.1\.1"):
        disenar(s.b_mm, s.h_mm, demanda_viga(s.demanda), "DMI", Materiales(fc=14.0, fy=420, fyt=420))
