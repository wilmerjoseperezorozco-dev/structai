"""#559 S-03: guadua rolliza cotejada con la NSR-10 (capítulo G.12), con tabla y página.

Culmo De = 100 mm, t = 10 mm, con los valores de tabla sin modificar: F'c = 14 MPa (Tabla G.12.7-1, pág. G-109) y
E0,05 = 7 500 MPa (Tabla G.12.7-2, pág. G-109). Cálculo a mano:
  A  = π·(100² − 80²)/4               = 2 827,43 mm²
  r  = √(100² + 80²)/4  (G.12.9-4)    = 32,0156 mm
  Ck = 2,565·√(7 500/14)  (G.12.9-6)  = 59,368
  L = 900 mm:   λ = 28,11 < 30   ⇒ corta,       fc = 14 MPa                          N = 39,584 kN  (G.12.9-7)
  L = 1 500 mm: λ = 46,85 < Ck   ⇒ intermedia,  fc = 14·(1 − 0,4·(46,85/59,37)³) = 11,2476 MPa, N = 31,802 kN  (G.12.9-8)
  L = 2 500 mm: λ = 78,09 ≥ Ck   ⇒ larga,       fc = 3,3·7 500/78,09² = 4,0590 MPa,   N = 11,477 kN  (G.12.9-9)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import familias as f
from src import optimo as op
from src import secciones as s

CULMO = s.culmos(100, 10, [(0.0, 0.0)], unidos=False)


def test_constantes_de_tabla_con_pagina():
    assert f.ESFUERZOS_ADMISIBLES_GUADUA == {"Fb": 15.0, "Ft": 18.0, "Fc": 14.0, "Fp": 1.4, "Fv": 1.2}   # G.12.7-1, G-109
    assert f.MODULOS_GUADUA == {"E0.5": 9_500.0, "E0.05": 7_500.0, "Emin": 4_000.0}                  # G.12.7-2, G-109
    assert f.CD_GUADUA_COMPRESION["permanente"] == 0.90 and f.CD_GUADUA_COMPRESION["diez_minutos"] == 1.60  # G-111
    assert f.CM_GUADUA_FC[15] == 0.87 and f.CM_GUADUA_E[15] == 0.96                                  # G.12.7-5, G-112
    assert f.CT_GUADUA_FC["seco"][1] == 0.80 and f.CT_GUADUA_E["seco"][1] == 0.90                    # G.12.7-6, G-112
    assert f.K_GUADUA == {"articulada_articulada": 1.0, "empotrada_libre": 2.1}                      # G.12.9-1, G-120
    assert f.LAMBDA_MAX_GUADUA == 150.0 and f.T_MAX_GUADUA_C == 65.0


def test_radio_de_giro_coincide_con_g_12_9_4():
    assert CULMO.area == pytest.approx(2_827.43, abs=0.01)
    assert CULMO.r_min == pytest.approx(32.0156, abs=1e-4)
    assert f.ck_guadua(7_500, 14) == pytest.approx(59.368, abs=1e-3)


@pytest.mark.parametrize("l_mm, regimen, n_kN", [(900, "corta", 39.584), (1_500, "intermedia", 31.802),
                                                 (2_500, "larga", 11.477)])
def test_tres_tramos_a_mano(l_mm, regimen, n_kN):
    r = f.guadua(CULMO, 1, 14.0, 7_500.0, 1.0, l_mm)
    assert r.regimen == regimen
    assert r.capacidad_kN == pytest.approx(n_kN, abs=1e-3)


def test_modificacion_diez_minutos_ch15_45_grados_seco():
    """F'c = 14·CD 1,60·Cm 0,87·Ct 0,80 = 15,5904 MPa; E'0,05 = 7 500·Cm 0,96·Ct 0,90 = 6 480 MPa (sin CD)."""
    g = f.guadua_modificada("diez_minutos", 15, 45, "seco")
    assert g["fc_mod"] == pytest.approx(15.5904, abs=1e-6)
    assert g["e05_mod"] == pytest.approx(6_480.0, abs=1e-6)


def test_ch_intermedio_toma_la_columna_siguiente():
    assert f.guadua_modificada("diez_anos", 14.5)["fc_mod"] == pytest.approx(14 * 0.87)


def test_temperatura_mayor_a_65_se_rechaza():
    with pytest.raises(ValueError, match="G.12.6.7"):
        f.guadua_modificada("diez_anos", 12, 70)


def test_saltos_de_la_norma_documentados():
    """Los saltos que midió Codex salen de la propia norma: en λ = 30 la caída es 0,4·(30/Ck)³ (= 8,0 % con
    Ck = 51,3, el caso de Codex) y en λ = Ck pasa de 0,60·F'c a 3,3·E0,05/Ck² (≈ 0,50·F'c)."""
    assert 0.4 * (30 / 51.3) ** 3 == pytest.approx(0.0800, abs=1e-3)
    r = f.guadua(CULMO, 1, 14.0, 7_500.0, 1.0, 1_500)
    assert any("dos saltos propios" in x for x in r.supuestos)


def test_materiales_desde_tabla_en_el_optimo():
    m = op.materiales_guadua_nsr10(700.0, duracion="permanente")
    assert m.fc_guadua == pytest.approx(14 * 0.90) and m.e05_guadua == 7_500.0
    assert op.optimo("guadua", "culmos", 3.0, 1.0, 10, 5, m) is not None
