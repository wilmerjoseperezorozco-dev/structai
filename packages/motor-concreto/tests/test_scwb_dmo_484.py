"""#484: columna fuerte–viga débil también en DMO (NSR-10 C.21.3.6.1/.2, ΣMnc ≥ 1,2·ΣMnb). DES y DMI no cambian."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

from src.columna import disenar_columna
from src.contrato_elementos import SolicitudColumnaConcreto, columna_contrato

from test_columna import M, _dem
from test_contrato_elementos import COLUMNA


def _con_nudo():
    return _dem(nudos=((True, np.array([600.0]), np.array([400.0])),))


def _v(d, norma):
    return [v for v in d.verificaciones if v.norma == norma]


def test_dmo_con_nudos_exige_columna_fuerte_viga_debil_c_21_3_6_1_c_21_3_6_2():
    r = disenar_columna(450, 450, _con_nudo(), "DMO", M, mnb_int=150.0, mnb_ext=90.0)
    assert r and all(_v(d, "C.21.3.6.2") and _v(d, "C.21.3.6.2")[0].capacidad >= 1.0 for d in r)


def test_dmo_con_vigas_muy_fuertes_no_devuelve_columnas_debiles_c_21_3_6_2():
    sin = disenar_columna(450, 450, _dem(), "DMO", M)
    con = disenar_columna(450, 450, _con_nudo(), "DMO", M, mnb_int=900.0, mnb_ext=900.0)
    assert sin and len(con) < len(sin)


def test_dmo_sin_nudos_no_verifica_y_no_finge_c_21_3_6_2():
    assert all(not _v(d, "C.21.3.6.2") for d in disenar_columna(450, 450, _dem(), "DMO", M))


def test_dmi_no_cambia_aunque_traiga_nudos():
    a = disenar_columna(450, 450, _dem(), "DMI", M)
    b = disenar_columna(450, 450, _con_nudo(), "DMI", M, mnb_int=900.0, mnb_ext=900.0)
    assert [(d.n_cara, d.dia, d.estribo) for d in a] == [(d.n_cara, d.dia, d.estribo) for d in b]


def test_des_sigue_citando_c_21_6_2_2():
    r = disenar_columna(450, 450, _con_nudo(), "DES", M, mnb_int=150.0, mnb_ext=90.0)
    assert r and all(_v(d, "C.21.6.2.2") and not _v(d, "C.21.3.6.2") for d in r)


def test_contrato_dmo_sin_nudo_lo_avisa_c_21_3_6_2():
    r = columna_contrato(SolicitudColumnaConcreto(**{**COLUMNA, "nivel": "DMO"}))
    assert any("C.21.3.6.2" in a for a in r.advertencias)


def test_contrato_dmo_con_nudo_verifica_c_21_3_6_2():
    nudo = dict(interior=True, suma_mnb_kn_m=150.0, pu_columna_superior_kn=[400.0, 300.0])
    r = columna_contrato(SolicitudColumnaConcreto(**{**COLUMNA, "nivel": "DMO", "nudo": nudo}))
    assert r.valor.factible and not any("C.21.3.6.2" in a for a in r.advertencias)
    assert all(any(v.norma == "C.21.3.6.2" for v in a.verificaciones) for a in r.valor.armados)
