"""#418 F1: cortante del nudo DES (C.21.7.2.1, C.21.7.4.1, C.9.3.4(c)). Casos A–C resueltos a mano y publicados en el
issue antes de implementar."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.nudo import GAMMA_CONFINAMIENTO, PHI_NUDO, VigasNudo, ancho_efectivo, chequear_nudo, demanda_nudo


def test_caso_a_interior_cuatro_caras_c_21_7_4_1():
    r = chequear_nudo(nivel="DES", fc=28, fy=420, hc=500, bc=500, bw=400, confinamiento="cuatro_caras",
                      vigas=VigasNudo(400, 400, 400, 400),          # 400 ≥ 0,75·500 = 375 en las cuatro caras (#559 N-03)
                      as_neg_izq=1136, as_pos_izq=852, as_neg_der=1136, as_pos_der=852, vcol_n=150_000)
    assert r.vu_n == pytest.approx(893_700, rel=1e-9)
    assert r.bj_mm == 500 and r.aj_mm2 == 250_000
    assert r.phi_vn_n == pytest.approx(1_911_555.32, rel=1e-6)
    assert r.cumple


def test_caso_b_exterior_tres_caras_c_21_7_2_1():
    r = chequear_nudo(nivel="DES", fc=28, fy=420, hc=400, bc=400, bw=300, confinamiento="tres_caras_o_dos_opuestas",
                      vigas=VigasNudo(300, None, 300, 300),         # nudo exterior: 300 ≥ 0,75·400 en tres caras
                      as_neg_izq=1704, as_pos_izq=852, vcol_n=100_000)
    assert r.vu_n == pytest.approx(794_600, rel=1e-9)
    assert r.bj_mm == 400
    assert r.phi_vn_n == pytest.approx(863_573.23, rel=1e-6)
    assert r.cumple and r.utilizacion == pytest.approx(794_600 / 863_573.23, rel=1e-6)


def test_caso_c_viga_excentrica_en_columna_ancha_no_cumple_c_21_7_4_1():
    r = chequear_nudo(nivel="DES", fc=21, fy=420, hc=400, bc=600, bw=250, confinamiento="otro",
                      as_neg_izq=1000, as_pos_izq=0, x=150)
    assert r.vu_n == pytest.approx(525_000, rel=1e-9)
    assert r.bj_mm == 300
    assert r.phi_vn_n == pytest.approx(467_422.72, rel=1e-6)
    assert not r.cumple and not r.verificaciones[0].cumple


def test_phi_085_c_9_3_4_y_gammas_ordenados_c_21_7_4_1():
    assert PHI_NUDO == 0.85
    g = GAMMA_CONFINAMIENTO
    assert g["cuatro_caras"] > g["tres_caras_o_dos_opuestas"] > g["otro"]
    assert (g["cuatro_caras"], g["tres_caras_o_dos_opuestas"], g["otro"]) == (1.7, 1.2, 1.0)


def test_demanda_crece_con_as_y_fy_c_21_7_2_1():
    base = demanda_nudo(420, 1000, 500, 1000, 500)
    assert demanda_nudo(420, 1200, 500, 1000, 500) > base
    assert demanda_nudo(520, 1000, 500, 1000, 500) > base
    assert base == pytest.approx(1.25 * 420 * 1500)
    assert demanda_nudo(420, 1000, 500, 1000, 500, vcol_n=100_000) == pytest.approx(base - 100_000)
    # sin vigas del otro lado (nudo exterior) gobierna la mayor de las dos caras de la única viga
    assert demanda_nudo(420, 800, 1100) == pytest.approx(1.25 * 420 * 1100)


def test_ancho_efectivo_nunca_supera_bc_c_21_7_4_1():
    for bc in (300, 400, 600, 900):
        for hc in (300, 500, 800):
            for bw in (200, 300, 450):
                for x in (bc / 2, bc / 3, 60):
                    bj = ancho_efectivo(bc, hc, bw, x)
                    assert 0 < bj <= bc
                    if bc > bw:
                        assert bj <= bw + hc + 1e-9 and bj <= 2 * x + 1e-9
    with pytest.raises(ValueError):
        ancho_efectivo(400, 400, 300, x=250)


def test_dmo_y_dmi_se_rechazan_con_la_razon_c_21_3_5_12():
    for nivel in ("DMO", "DMI"):
        with pytest.raises(ValueError, match="C.11.10"):
            chequear_nudo(nivel=nivel, fc=28, fy=420, hc=400, bc=400, bw=300, confinamiento="otro",
                          as_neg_izq=1000, as_pos_izq=500)


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        chequear_nudo(nivel="DES", fc=28, fy=420, hc=400, bc=400, bw=300, confinamiento="dos_caras",  # type: ignore
                      as_neg_izq=1000, as_pos_izq=500)
    with pytest.raises(ValueError):
        demanda_nudo(420, -1, 0)
    assert math.isfinite(chequear_nudo(nivel="DES", fc=28, fy=420, hc=400, bc=400, bw=300, confinamiento="otro",
                                       as_neg_izq=0, as_pos_izq=0).utilizacion)
