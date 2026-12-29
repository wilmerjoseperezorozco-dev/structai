"""#418 F3b: refuerzo transversal del nudo DES (C.21.7.3; remite a C.21.6.4.2/.3/.4/.7). Caso A preregistrado en el issue."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.nudo import refuerzo_transversal_nudo

BASE = dict(nivel="DES", h=500, b=500, n_cara=4, dia="6", estribo="3", fc=28, fyt=420, h_viga_min=600, bw_max=400)


def _ash_por_mm():
    """Cuenta a mano de C-21-7/-8 (C.21.6.4.4(b)) para la columna 500×500, rec. 40, estribo #3."""
    bc = 500 - 2 * 40        # #716: bc entre bordes externos del estribo (NSR-10 C.2), igual que Ach
    return max(0.3 * bc * 28 / 420 * (250_000 / 420**2 - 1), 0.09 * bc * 28 / 420)


def test_caso_a_completo_c_21_7_3_1():
    r = refuerzo_transversal_nudo(**BASE, cuatro_caras=False)
    assert r.ash_prov_mm2 == pytest.approx(4 * math.pi / 4 * 9.5**2)
    assert r.ash_prov_mm2 / _ash_por_mm() == pytest.approx(82.77 * 410.5 / 420, abs=0.01)  # 80,90: el 82,77 del issue usaba bc = 410,5 (#716)
    assert r.s_mm == 75 and r.n_juegos == 8                                     # límite C.21.6.4.3 = 114,6 mm
    assert r.ash_req_mm2 == pytest.approx(_ash_por_mm() * 75)
    assert r.cumple and not r.reducido


def test_caso_a_cuatro_caras_c_21_7_3_2():
    r = refuerzo_transversal_nudo(**BASE, cuatro_caras=True)
    assert r.s_mm == 150 and r.n_juegos == 4                                    # mitad de Ash → 161,8 (#716); tope 150 mm
    assert r.ash_req_mm2 == pytest.approx(0.5 * _ash_por_mm() * 150)
    assert r.reducido and r.cumple


def test_cuatro_caras_nunca_pide_mas_juegos_c_21_7_3_2():
    for h in (400, 500, 600, 800):
        for n in (2, 3, 4, 5):
            for e in ("3", "4"):
                kw = dict(BASE, h=h, b=h, n_cara=n, estribo=e)
                assert (refuerzo_transversal_nudo(**kw, cuatro_caras=True).n_juegos
                        <= refuerzo_transversal_nudo(**kw, cuatro_caras=False).n_juegos)


def test_viga_mas_ancha_que_la_columna_no_cumple_c_21_7_3_3():
    r = refuerzo_transversal_nudo(**dict(BASE, bw_max=550), cuatro_caras=False)
    assert not r.cumple
    assert [v.norma for v in r.verificaciones if not v.cumple] == ["C.21.7.3.3"]


def test_recubrimiento_mayor_de_100_no_cumple_c_21_6_4_7():
    r = refuerzo_transversal_nudo(**dict(BASE, h=800, b=800, estribo="4"), cuatro_caras=False, recubrimiento=110)
    assert not r.cumple and any("C.21.6.4.7" in v.norma and not v.cumple for v in r.verificaciones)


def test_dmo_se_rechaza_c_21_3_5_12():
    with pytest.raises(ValueError, match="C.11.10"):
        refuerzo_transversal_nudo(**dict(BASE, nivel="DMO"), cuatro_caras=False)


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        refuerzo_transversal_nudo(**dict(BASE, h_viga_min=0), cuatro_caras=False)
    with pytest.raises(ValueError):
        refuerzo_transversal_nudo(**dict(BASE, n_cara=1), cuatro_caras=False)
