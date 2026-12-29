"""#486: confinamiento de columnas DMO. C.21.3.5.8 (ramas o ganchos a ≤ 350 mm) y C.21.3.5.11 (fuera de ℓo, s ≤ 2 veces la
separación usada en ℓo). #500: hx se mide en la cara mayor de una columna rectangular (C.21.6.4.2, C-21-5)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.columna import SeccionColumna, disenar_columna, so_des

from test_columna import M, _dem


def _dmo(h, b, **kw):
    return disenar_columna(h, b, _dem(**kw), "DMO", M)


def test_hx_maximo_350_tambien_en_dmo_c_21_3_5_8():
    r = _dmo(900, 900, P=(2500.0,))
    assert r and all(SeccionColumna(d.h, d.b, d.n_cara, d.dia, d.estribo).hx <= 350.0 for d in r)
    assert all(any(v.norma == "C.21.3.5.8" for v in d.verificaciones) for d in r)


def test_dmo_descarta_secciones_con_hx_mayor_que_350_c_21_3_5_8():
    """900×400 con 3 barras #8 por cara cumple cuantía (1,13 %) pero deja hx ≈ 388 mm en la cara mayor: se descarta."""
    sec = SeccionColumna(900, 400, 3, "8", "3")
    assert sec.hx > 350.0 and 0.01 <= sec.rho <= 0.04
    r = _dmo(900, 400, P=(2000.0,))
    assert r and all(d.n_cara > 3 for d in r)


def test_s_fuera_no_pasa_de_2_veces_la_s_usada_en_lo_c_21_3_5_11():
    for d in _dmo(450, 450, V=10.0) + _dmo(500, 500, V=300.0, V_sismo=250.0):
        assert d.s_fuera <= 2 * d.s_conf + 1e-9


def test_hx_de_columna_rectangular_es_el_de_la_cara_mayor_c_21_6_4_2():
    sec = SeccionColumna(800, 400, 3, "7", "4", 40.0)
    assert sec.hx == pytest.approx((800 - 2 * sec.d_borde) / 2) and sec.hx > sec.sep_barras


def test_so_des_de_columna_rectangular_usa_hx_de_la_cara_mayor_c_21_6_4_3():
    for d in disenar_columna(800, 400, _dem(), "DES", M, mnb_int=80, mnb_ext=40):
        hx = SeccionColumna(d.h, d.b, d.n_cara, d.dia, d.estribo).hx
        assert hx <= 350.0 and d.s_conf <= so_des(hx) + 1e-9


def test_columna_cuadrada_no_cambia_con_hx():
    sec = SeccionColumna(500, 500, 3, "7", "4", 40.0)
    assert sec.hx == pytest.approx(sec.sep_barras)
