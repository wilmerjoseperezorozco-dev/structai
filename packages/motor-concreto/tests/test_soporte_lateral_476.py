"""C.21.5.3.3 (DES, #476) y C.21.3.4.7 (DMO, #504) → C.7.10.5.3: soporte lateral de las barras longitudinales en las
zonas de confinamiento de vigas.

Preregistro (issue): con 2 o 3 barras por cara y ≤ 150 mm libres, cero cambio en el armado (solo se agrega la
verificación); con 4 o más barras aparecen ganchos suplementarios y sube el acero transversal.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import cantidades_costo as cc
from src import diseno_viga as dv
from src.viga import AREA_MM2, DIAMETRO_MM, Materiales

M = Materiales(fc=28, fy=420, fyt=420)


@pytest.mark.parametrize("n,esperado", [(2, 0), (3, 0), (4, 1), (5, 1), (6, 2), (7, 2), (8, 3)])
def test_barras_alternas_apoyadas_c_7_10_5_3(n, esperado):
    # b = 300, barra #6, estribo #3: todas las separaciones libres < 150 mm → gobierna "barra alterna"
    assert dv.barras_con_gancho(300, n, "6", "3", 40) == esperado


def test_tres_barras_a_mas_de_150_libres_requieren_gancho_c_7_10_5_3():
    # b = 450, 3 #5, estribo #3: x0 = 40 + 9,5 + 7,95 = 57,45; paso = (450 − 114,9)/2 = 167,55; libre = 151,6 > 150
    x0 = 40 + DIAMETRO_MM["3"] + DIAMETRO_MM["5"] / 2
    assert (450 - 2 * x0) / 2 - DIAMETRO_MM["5"] > 150
    assert dv.barras_con_gancho(450, 3, "5", "3", 40) == 1
    assert dv.barras_con_gancho(400, 3, "5", "3", 40) == 0


def test_ganchos_por_estribo_iguales_o_distintos():
    assert dv.ganchos_por_estribo(300, 4, 4, "6", "3", 40) == 1           # mismo x arriba y abajo: un gancho amarra los dos
    assert dv.ganchos_por_estribo(300, 4, 6, "6", "3", 40) == 1 + 2       # posiciones distintas: se suman (lado seguro)


DEM = dv.DemandaViga(6.0, 300, 150, 200, 260, 120, 40, 160)


def test_disenos_des_declaran_y_verifican_ganchos_c_21_5_3_3():
    ds = dv.disenar(300, 600, DEM, "DES", M)
    assert ds
    for d in ds:
        req = max(dv.barras_con_gancho(300, n, d.dia, d.estribo_dia, 40) for n in (d.n_sup, d.n_inf))
        v = next(x for x in d.verificaciones if x.norma == "C.21.5.3.3 / C.7.10.5.3")
        assert v.cumple and v.demanda == req
        assert d.ganchos_por_estribo == dv.ganchos_por_estribo(300, d.n_sup, d.n_inf, d.dia, d.estribo_dia, 40)
        assert d.n_ganchos == d.ganchos_por_estribo * dv.contar_estribos_confinamiento(6000, 600, d.s_conf)
    assert any(d.ganchos_por_estribo > 0 for d in ds)


def test_dmi_sin_ganchos():
    """DMI no tiene zona de confinamiento: sin ganchos ni verificación de soporte lateral."""
    for d in dv.disenar(300, 600, DEM, "DMI", M):
        assert d.ganchos_por_estribo == d.n_ganchos == 0
        assert not any("C.7.10.5.3" in x.norma for x in d.verificaciones)


def test_disenos_dmo_declaran_y_verifican_ganchos_c_21_3_4_7():
    """#504: C.21.3.4.7 exige en DMO el mismo soporte lateral de C.7.10.5.3 donde hay estribos de confinamiento."""
    ds = dv.disenar(300, 600, DEM, "DMO", M)
    assert ds
    for d in ds:
        req = max(dv.barras_con_gancho(300, n, d.dia, d.estribo_dia, 40) for n in (d.n_sup, d.n_inf))
        v = next(x for x in d.verificaciones if x.norma == "C.21.3.4.7 / C.7.10.5.3")
        assert v.cumple and v.demanda == req
        assert not any(x.norma == "C.21.5.3.3 / C.7.10.5.3" for x in d.verificaciones)
        assert d.ganchos_por_estribo == dv.ganchos_por_estribo(300, d.n_sup, d.n_inf, d.dia, d.estribo_dia, 40)
        assert d.n_ganchos == d.ganchos_por_estribo * dv.contar_estribos_confinamiento(6000, 600, d.s_conf)
    assert any(d.ganchos_por_estribo > 0 for d in ds)


def test_dmo_con_dos_o_tres_barras_por_cara_no_cambia_c_21_3_4_7():
    """Preregistro de #504: con 2 o 3 barras por cara (b = 300, separación libre < 150 mm) no hay ganchos."""
    for d in dv.disenar(300, 600, DEM, "DMO", M):
        if max(d.n_sup, d.n_inf) <= 3:
            assert d.ganchos_por_estribo == d.n_ganchos == 0


def test_conteo_de_confinamiento_es_el_de_contar_estribos():
    for ln, h, sc, sm in ((6000, 600, 100, 200), (3000, 500, 125, 250), (2000, 700, 75, 150)):
        n_conf = dv.contar_estribos_confinamiento(ln, h, sc)
        len_conf = min(2 * h, ln / 2)
        assert dv.contar_estribos(ln, h, sc, sm, True) == n_conf + max(0, math.ceil((ln - 2 * len_conf) / sm) - 1)


def test_cantidades_suman_el_acero_de_los_ganchos():
    d = next(x for x in dv.disenar(300, 600, DEM, "DES", M) if x.n_ganchos > 0)
    import dataclasses
    sin = cc.cantidades_viga(dataclasses.replace(d, n_ganchos=0), 6.0)
    con = cc.cantidades_viga(d, 6.0)
    kg = AREA_MM2[d.estribo_dia] * 1e-6 * cc.DENSIDAD_ACERO_KG_M3 * cc.longitud_gancho_m(600, 40, d.estribo_dia) * d.n_ganchos
    assert con.acero_kg - sin.acero_kg == pytest.approx(kg, rel=1e-9)
