"""Matriz de cobertura de columna DES/DMO (#473): una prueba por numeral `implementado` de
docs/cobertura/numerales_columna.json. Cada prueba cita su numeral y comprueba el comportamiento, no solo lo nombra.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src.columna import (BARRAS_COL, ESTRIBOS_COL, N_CARA, RHO_MAX, RHO_MIN, SeccionColumna, ash_requerido, curva,
                         disenar_columna, mn_arr, momentos_diseno, so_des)
from src.viga import AREA_MM2, DIAMETRO_MM, Materiales

from test_columna import M, _dem


def _disenos(nivel, h=500, b=500, **kw):
    return disenar_columna(h, b, _dem(**kw), nivel, M, mnb_int=80.0, mnb_ext=40.0)


def _v(d, norma):
    return next(v for v in d.verificaciones if v.norma == norma)


def test_dimension_minima_300_en_des_c_21_6_1_1():
    assert disenar_columna(290, 400, _dem(), "DES", M, mnb_int=80, mnb_ext=40) == []
    d = _disenos("DES", 300, 300)[0]
    assert _v(d, "C.21.6.1.1").cumple


def test_relacion_de_lados_0_4_en_des_c_21_6_1_2():
    assert disenar_columna(300, 800, _dem(), "DES", M, mnb_int=80, mnb_ext=40) == []      # 0,375 < 0,4
    assert _v(_disenos("DES", 400, 800)[0], "C.21.6.1.2").capacidad == pytest.approx(0.5)


def test_columna_fuerte_viga_debil_en_des_c_21_6_2_2():
    """C.21.6.2.1: el motor siempre exige C.21.6.2.2 (no usa la alternativa C.21.6.2.3)."""
    assert all(_v(d, "C.21.6.2.2").capacidad >= 1.0 for d in _disenos("DES"))


@pytest.mark.parametrize("nivel,norma", [("DES", "C.21.6.3.1"), ("DMO", "C.21.3.5.2 / C.10.9.1")])
def test_cuantia_entre_1_y_4_por_ciento_c_21_6_3_1_c_21_3_5_2_c_10_9_1(nivel, norma):
    assert (RHO_MIN, RHO_MAX) == (0.01, 0.04)
    for d in _disenos(nivel):
        rho = (4 * d.n_cara - 4) * AREA_MM2[d.dia] / (d.h * d.b)
        assert RHO_MIN <= rho <= RHO_MAX and _v(d, norma)


def test_al_menos_cuatro_barras_c_10_9_2():
    assert min(4 * n - 4 for n in N_CARA) == 4


def test_estribo_minimo_numero_3_hasta_numero_10_y_numero_4_con_numero_11_c_7_10_5_1():
    """Cambio declarado en #460 F3: BARRAS_COL llega a #11, así que la regla se verifica en los diseños, no en la tupla."""
    assert "3" in ESTRIBOS_COL and "4" in ESTRIBOS_COL and min(int(e) for e in ESTRIBOS_COL) >= 3
    assert max(int(b) for b in BARRAS_COL) == 11
    r = disenar_columna(700, 700, _dem(P=(3000.0,), Ms=((500.0, 500.0),), V=200.0), "DMO", M)
    assert r and all(int(d.estribo) >= (4 if int(d.dia) >= 11 else 3) for d in r)
    assert any(d.dia == "11" for d in r)


def test_longitud_lo_en_des_c_21_6_4_1():
    for d in _disenos("DES", 500, 500, P=(1500.0,)):                       # Pu > Ag·f'c/10: reglas de columna (#487)
        assert d.lo_mm == pytest.approx(max(500, 2600 / 6, 450.0))


def test_separacion_en_lo_des_c_21_6_4_3():
    for d in _disenos("DES"):
        hx = SeccionColumna(d.h, d.b, d.n_cara, d.dia, d.estribo).sep_barras
        assert d.s_conf <= min(min(d.h, d.b) / 4, 6 * DIAMETRO_MM[d.dia], so_des(hx)) + 1e-9


def test_hx_maximo_350_en_des_c_21_6_4_2():
    for d in disenar_columna(900, 900, _dem(P=(2500.0,)), "DES", M, mnb_int=80, mnb_ext=40):
        assert SeccionColumna(d.h, d.b, d.n_cara, d.dia, d.estribo).sep_barras <= 350.0


@pytest.mark.parametrize("nivel,k1,k2", [("DES", 0.3, 0.09), ("DMO", 0.2, 0.06)])
def test_ash_ecuaciones_c_21_6_4_4_y_c_21_3_5_7(nivel, k1, k2):
    sec = SeccionColumna(500, 500, 3, "7", "4", 40.0)
    bc = 500 - 2 * 40            # #716: entre bordes externos del estribo, como Ach (NSR-10 C.2)
    ag, ach = 500 * 500, (500 - 80) ** 2
    assert bc ** 2 == ach
    esperado = max(k1 * 100 * bc * M.fc / M.fyt * (ag / ach - 1), k2 * 100 * bc * M.fc / M.fyt)
    assert ash_requerido(sec, 100, M, nivel) == pytest.approx(esperado)
    for d in _disenos(nivel):
        assert _v(d, "C.21-7/-8" if nivel == "DES" else "C.21-2/-3").cumple


def test_separacion_fuera_de_lo_des_c_21_6_4_5():
    for d in _disenos("DES"):
        assert d.s_fuera <= min(6 * DIAMETRO_MM[d.dia], 150.0) + 1e-9


def test_cortante_de_diseno_con_mpr_c_21_6_5_1():
    for d in _disenos("DES", V=10.0):
        cv = curva(d.h, d.b, d.n_cara, d.dia, d.estribo, 40.0, M.fc, M.fy, 1.25, False)
        ve = max(2 * float(mn_arr(cv, np.array([600.0])).max()) / 2.6, 10.0)
        assert _v(d, "C.21.6.5.1/.2").demanda == pytest.approx(ve)


def test_vc_cero_si_domina_el_sismo_y_axial_bajo_c_21_6_5_2():
    # Pu = 100 kN < Ag·f'c/20 = 350 kN y V_sismo grande: Vc = 0 → más estribos que con axial alto
    bajo = _disenos("DES", P=(100.0,), V_sismo=1000.0)
    alto = _disenos("DES", P=(2000.0,), V_sismo=1000.0)
    assert bajo and alto and min(d.s_conf for d in bajo) <= min(d.s_conf for d in alto)


def test_dimension_minima_250_en_dmo_c_21_3_5_1():
    assert disenar_columna(240, 400, _dem(), "DMO", M) == []
    r = disenar_columna(250, 300, _dem(P=(300,), Mns=((2.0, 2.0),), Ms=((5.0, 5.0),), V=10, V_sismo=10), "DMO", M)
    assert r and _v(r[0], "C.21.3.5.1").cumple


def test_so_y_lo_en_dmo_c_21_3_5_6():
    for d in _disenos("DMO", 500, 500, P=(1500.0,)):                       # Pu > Ag·f'c/10 (#487)
        assert d.s_conf <= min(8 * DIAMETRO_MM[d.dia], 16 * DIAMETRO_MM[d.estribo], 500 / 3, 150.0) + 1e-9
        assert d.lo_mm == pytest.approx(max(2600 / 6, 500.0, 500.0))


def test_cortante_dmo_con_momentos_nominales_c_21_3_3():
    for d in _disenos("DMO", V=10.0):
        cv = curva(d.h, d.b, d.n_cara, d.dia, d.estribo, 40.0, M.fc, M.fy, 1.0, False)
        ve = max(2 * float(mn_arr(cv, np.array([600.0])).max()) / 2.6, 10.0)
        assert _v(d, "C.21.3.3").demanda == pytest.approx(ve)


def test_separacion_dmi_c_7_10_5_2():
    for d in _disenos("DMI", V=1.0):
        assert d.s_conf <= min(16 * DIAMETRO_MM[d.dia], 48 * DIAMETRO_MM[d.estribo], min(d.h, d.b)) + 1e-9


def test_esbeltez_se_ignora_hasta_22_y_r_es_0_3h_c_10_10_1_c_10_10_1_2():
    mu, esb = momentos_diseno(450, 450, _dem(k_lu=0.3 * 450 * 22 / 1000), M)
    assert esb == pytest.approx(22.0) and mu[0] == pytest.approx(80.0)          # sin magnificar


def test_magnificacion_con_ei_0_4_y_momento_minimo_c_10_10_6_1_c_10_10_6_5():
    """Segundo orden por magnificación de momentos (C.10.10.2, C.10.10.2.2, C.10.10.5, C.10.10.6), δns con Cm = 1,0.

    C.10-11 con C.10.10.6.5: Mc = δns·max(M2, M2,mín); el mínimo también se magnifica (#496). Pc con k ≤ 1 (#492)."""
    h = 400.0
    mu, esb = momentos_diseno(h, h, _dem(P=(1500.0,), Mns=((1.0, 1.0),), Ms=((1.0, 1.0),), k_lu=4.0), M)
    ec = 4700 * math.sqrt(M.fc)
    pc = math.pi ** 2 * (0.4 * ec * h ** 4 / 12 / 1.7) / 2600.0 ** 2 / 1e3
    m_min = 1500.0 * (15 + 0.03 * h) / 1e3
    dns = 1 / (1 - 1500.0 / (0.75 * pc))
    assert esb > 22 and m_min > 2.0 and mu[0] == pytest.approx(dns * m_min)


def test_delta_s_solo_sobre_momentos_de_sismo_c_10_10_7():
    a, _ = momentos_diseno(450, 450, _dem(delta_s=1.3), M)
    assert a[0] == pytest.approx(20.0 + 1.3 * 60.0)


def test_beta_dns_no_mayor_que_1_c_10_10_6_2():
    from pydantic import ValidationError
    from src.contrato_elementos import SolicitudColumnaConcreto
    from test_contrato_elementos import COLUMNA
    with pytest.raises(ValidationError):
        SolicitudColumnaConcreto(**{**COLUMNA, "beta_dns": 1.1})


def test_todas_las_barras_con_apoyo_lateral_c_7_10_5_3():
    """El motor supone una rama de estribo o gancho en cada barra del perímetro: Av = n·Ab en el cortante."""
    for d in _disenos("DMI", V=400.0):
        sec = SeccionColumna(d.h, d.b, d.n_cara, d.dia, d.estribo)
        v = _v(d, "C.11.2.1.1 / C.11.4.7.2")
        vc = 0.17 * math.sqrt(M.fc) * d.b * (d.h - sec.d_borde) / 1000
        vs = d.n_cara * AREA_MM2[d.estribo] * M.fyt_cortante * (d.h - sec.d_borde) / d.s_conf / 1000
        assert v.capacidad == pytest.approx(0.75 * (vc + vs))


def test_estribos_de_confinamiento_en_dmo_c_21_3_5_4():
    """C.21.3.5.4: estribos de confinamiento según C.21.3.5.6 a C.21.3.5.11 (Ash y so), salvo que el cortante pida más."""
    for d in _disenos("DMO"):
        assert _v(d, "C.21.3.5.6").cumple and _v(d, "C.21-2/-3").cumple and _v(d, "C.21.3.5.11").cumple
