"""v2 del motor de licuación (#330): ΔN por finos, MSF(N) y Kσ de Boulanger e Idriss (2014). Valores a mano."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import spt  # noqa: E402


def test_delta_n_finos_a_mano():
    assert spt.delta_n_finos_bi2014(0.0) == pytest.approx(0.0, abs=1e-12)
    assert spt.delta_n_finos_bi2014(5.0) == pytest.approx(math.exp(1.63 + 9.7 / 5.01 - (15.7 / 5.01) ** 2))  # ≈ 0,34
    assert spt.delta_n_finos_bi2014(35.0) == pytest.approx(5.51, abs=0.01)
    assert spt.delta_n_finos_bi2014(80.0) == pytest.approx(5.5, abs=0.15)  # tiende a e^1,63 ≈ 5,1–5,6


def test_finos_altos_corrigen_menos_que_la_v1():
    # el diagnóstico de #328: con FC ≥ 35 la v1 (5 + 1,2·N) daba arena limpia equivalente demasiado densa
    n_v1, borde = spt.corregir_finos(n1_60=10.0, finos_pct=40.0)
    n_v2, aviso = spt.corregir_finos_v2(n1_60=10.0, finos_pct=40.0)
    assert (n_v1, borde) == (17.0, True)
    assert n_v2 == pytest.approx(15.58, abs=0.01) and aviso  # ΔN(40) = 5,58
    assert not spt.corregir_finos_v2(n1_60=10.0, finos_pct=20.0)[1]


def test_msf_neutro_en_mw_7_5():
    for n in (0.0, 10.0, 25.0):
        assert spt.msf_bi2014(7.5, n) == pytest.approx(1.0, abs=2e-3)


def test_msf_acotado_frente_a_idriss_en_mw_5():
    # MSF_max = 1,09 + (10/31,5)² = 1,191; MSF = 1 + 0,191·(8,64·e^(−1,25) − 1,325) = 1,220
    assert spt.msf_bi2014(5.0, 10.0) == pytest.approx(1.220, abs=2e-3)
    assert spt.msf_idriss(5.0) == pytest.approx(2.82, abs=0.01)
    assert spt.msf_bi2014(5.0, 40.0) == pytest.approx(1.0 + 1.2 * (8.64 * math.exp(-1.25) - 1.325))  # tope 2,2


def test_k_sigma_a_mano():
    assert spt.k_sigma_bi2014(101.325, 10.0) == pytest.approx(1.0)
    # Cσ = 1/(18,9 − 2,55·√10) = 0,0923; Kσ = 1 − 0,0923·ln(200/101,325) = 0,937
    assert spt.k_sigma_bi2014(200.0, 10.0) == pytest.approx(0.937, abs=1e-3)
    assert spt.k_sigma_bi2014(50.0, 10.0) == 1.0  # solo reduce
    # (N1)60cs se acota en 37: Cσ = 1/(18,9 − 2,55·√37) = 0,295 (no llega al tope 0,3)
    assert spt.k_sigma_bi2014(400.0, 60.0) == pytest.approx(1.0 - math.log(400 / 101.325) / (18.9 - 2.55 * math.sqrt(37.0)))
    assert spt.k_sigma_bi2014(400.0, 60.0) == spt.k_sigma_bi2014(400.0, 37.0)


def test_fs_v2_igual_a_v1_en_la_referencia_sin_finos():
    # Mw 7,5, σ'v = Pa, FC = 0: MSF = Kσ = 1 y ΔN = 0, así que la v2 coincide con la v1
    kw = dict(amax_g=0.3, sigma_v_kpa=180.0, sigma_v_efectivo_kpa=101.325, z_m=8.0, mw=7.5)
    fs_v1 = spt.factor_seguridad_estrato(n1_60cs=12.0, **kw)
    fs_v2, aviso = spt.factor_seguridad_estrato_v2(n1_60=12.0, finos_pct=0.0, **kw)
    assert fs_v2 == pytest.approx(fs_v1, rel=3e-3) and not aviso


def test_fs_v2_mas_conservador_en_los_puntos_debiles():
    base = dict(amax_g=0.25, sigma_v_kpa=150.0, sigma_v_efectivo_kpa=90.0, z_m=7.0)
    # Mw < 7: el MSF de Idriss premiaba mucho
    fs1 = spt.factor_seguridad_estrato(n1_60cs=12.0, mw=6.0, **base)
    fs2, _ = spt.factor_seguridad_estrato_v2(n1_60=12.0, finos_pct=0.0, mw=6.0, **base)
    assert fs2 < fs1
    # finos ≥ 35 %
    n_cs1, _ = spt.corregir_finos(n1_60=10.0, finos_pct=50.0)
    fs1 = spt.factor_seguridad_estrato(n1_60cs=n_cs1, mw=7.5, **base)
    fs2, aviso = spt.factor_seguridad_estrato_v2(n1_60=10.0, finos_pct=50.0, mw=7.5, **base)
    assert fs2 < fs1 and aviso
    # σ'v alta: Kσ < 1
    alto = dict(amax_g=0.25, sigma_v_kpa=330.0, sigma_v_efectivo_kpa=200.0, z_m=18.0, mw=7.5)
    assert spt.factor_seguridad_estrato_v2(n1_60=12.0, finos_pct=0.0, **alto)[0] < spt.factor_seguridad_estrato(n1_60cs=12.0, **alto)


def test_no_licuable_v2():
    fs, _ = spt.factor_seguridad_estrato_v2(n1_60=26.0, finos_pct=40.0, amax_g=0.3, sigma_v_kpa=100.0,
                                            sigma_v_efectivo_kpa=80.0, z_m=5.0, mw=7.0)
    assert fs == math.inf


@pytest.mark.parametrize("kw", [dict(finos_pct=-1.0), dict(finos_pct=101.0), dict(n1_60=-2.0), dict(mw=4.0)])
def test_entradas_invalidas(kw):
    base = dict(n1_60=10.0, finos_pct=10.0, amax_g=0.3, sigma_v_kpa=100.0, sigma_v_efectivo_kpa=80.0, z_m=5.0, mw=7.0)
    with pytest.raises(ValueError):
        spt.factor_seguridad_estrato_v2(**{**base, **kw})
