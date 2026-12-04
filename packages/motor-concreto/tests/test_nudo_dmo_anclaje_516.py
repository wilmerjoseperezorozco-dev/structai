"""#516: refuerzo transversal del nudo DMO (C.21.3.5.12 → C.11.10.2, C.11-13) y anclaje con gancho en nudos exteriores
(C.21.7.5.1 / C.12.5). Preregistro en el issue."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import nudo as n


def test_caso_a_dmo_p1_c_11_10_2():
    r = n.refuerzo_transversal_nudo_dmo(h=500, b=500, n_cara=4, dia="6", estribo="3", fc=21, fyt=420, h_viga_max=500)
    # so = mín(8·19,1; 16·9,5; 500/3; 150) = 150; Av,min a s = 150: 0,35·500·150/420 (0,062·√21 = 0,284 < 0,35)
    assert (r.s_mm, r.n_juegos) == (150, 4)
    assert r.ash_req_mm2 == pytest.approx(0.35 * 500 * 150 / 420)
    assert r.cumple and not r.reducido


def test_av_min_gobierna_con_fc_alto_y_estribo_pequeno_c_11_13():
    # f'c 56: 0,062·√56 = 0,464 > 0,35. Con 2 ramas #3 y columna de 900: s_av = 2·70,9·420/(0,464·900) = 142 → 125
    r = n.refuerzo_transversal_nudo_dmo(h=900, b=900, n_cara=2, dia="8", estribo="3", fc=56, fyt=420, h_viga_max=600)
    av = 2 * math.pi / 4 * 9.5 ** 2
    s_av = av * 420 / (0.062 * math.sqrt(56) * 900)
    assert r.s_mm == math.floor(min(150, s_av) / 25) * 25 == 125
    assert r.n_juegos == math.ceil(600 / 125)
    assert r.cumple


def test_la_altura_es_la_de_la_viga_mas_alta_c_11_10_2():
    a = n.refuerzo_transversal_nudo_dmo(h=500, b=500, n_cara=4, dia="6", estribo="3", fc=21, fyt=420, h_viga_max=450)
    b = n.refuerzo_transversal_nudo_dmo(h=500, b=500, n_cara=4, dia="6", estribo="3", fc=21, fyt=420, h_viga_max=700)
    assert (a.n_juegos, b.n_juegos) == (3, 5)


def test_des_sigue_pidiendo_su_propia_funcion():
    with pytest.raises(ValueError, match="refuerzo_transversal_nudo_dmo"):
        n.refuerzo_transversal_nudo(nivel="DMO", h=500, b=500, n_cara=4, dia="6", estribo="3", fc=21, fyt=420,
                                    h_viga_min=500, cuatro_caras=False)


def test_anclaje_des_p2_c_21_7_5_1():
    assert n.ldh_gancho(nivel="DES", dia="6", fy=420, fc=21) == pytest.approx(420 * 19.1 / (5.4 * math.sqrt(21)))
    assert n.anclaje_gancho_nudo(nivel="DES", dia="6", fy=420, fc=21, hc=400).cumple          # 324 ≤ 360
    r7 = n.anclaje_gancho_nudo(nivel="DES", dia="7", fy=420, fc=21, hc=400)
    assert not r7.cumple and r7.ldh_mm == pytest.approx(376.8, abs=0.1) and r7.disponible_mm == 360
    assert n.anclaje_gancho_nudo(nivel="DES", dia="7", fy=420, fc=21, hc=500).cumple


def test_ldh_minimos_8db_y_150_c_21_7_5_1():
    assert n.ldh_gancho(nivel="DES", dia="3", fy=420, fc=56) == 150.0                        # 98 mm y 76 mm < 150
    assert n.ldh_gancho(nivel="DES", dia="11", fy=280, fc=56) == pytest.approx(max(8 * 35.8, 280 * 35.8 / (5.4 * math.sqrt(56))))


def test_anclaje_dmo_c_12_5_2_es_mas_largo_que_des():
    dmo = n.ldh_gancho(nivel="DMO", dia="6", fy=420, fc=21)
    assert dmo == pytest.approx(0.24 * 420 / math.sqrt(21) * 19.1)
    assert dmo > n.ldh_gancho(nivel="DES", dia="6", fy=420, fc=21)     # 0,24 > 1/5,4: C.21-9 ya incluye los factores
    assert "C.12.5" in n.anclaje_gancho_nudo(nivel="DMO", dia="6", fy=420, fc=21, hc=500).verificaciones[0].norma


def test_barras_fuera_de_c_21_7_5_y_entradas_invalidas():
    with pytest.raises(ValueError):
        n.ldh_gancho(nivel="DES", dia="14", fy=420, fc=28)
    with pytest.raises(ValueError):
        n.anclaje_gancho_nudo(nivel="DES", dia="6", fy=420, fc=28, hc=0)
    with pytest.raises(ValueError):
        n.refuerzo_transversal_nudo_dmo(h=500, b=500, n_cara=1, dia="6", estribo="3", fc=21, fyt=420, h_viga_max=500)
