"""#485: límites del segundo orden en columnas. C.10.10.2.1 (M con segundo orden ≤ 1,4 × M de primer orden),
C.10.10.7.3 (δs por 1/(1−Q) ≤ 1,5) y C.10.10.7.2 (k ≥ 1 con desplazamiento lateral)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest
from pydantic import ValidationError

from src.columna import RAZON_SEGUNDO_ORDEN_MAX, DemandaColumna, momentos_diseno, segundo_orden
from src.contrato_elementos import SolicitudColumnaConcreto, columna_contrato
from src.viga import Materiales

from test_contrato_elementos import COLUMNA

M = Materiales(fc=28.0, fy=420.0, fyt=420.0)


def _dem(P=600.0, Mns=20.0, Ms=60.0, delta_s=1.0, k_lu=2.6, lu=2.6):
    return DemandaColumna(P=np.array([P]), M_ns=np.array([[Mns, Mns]]), M_s=np.array([[Ms, Ms]]), V=10.0, V_sismo=10.0,
                          delta_s=delta_s, k_lu_max_m=k_lu, lu_min_m=lu, lu_max_m=lu, beta_dns=0.6, nudos=())


def test_razon_es_delta_s_sobre_la_parte_sismica_sin_esbeltez_c_10_10_2_1():
    _, esb, razon = segundo_orden(450, 450, _dem(delta_s=1.3), M)
    assert esb <= 22 and razon == pytest.approx((20 + 1.3 * 60) / 80)


def test_delta_s_que_lleva_la_razon_por_encima_de_1_4_no_se_disena_c_10_10_2_1():
    dem = _dem(Mns=0.0, Ms=60.0, delta_s=1.45)                      # solo sismo: razón = δs = 1,45 > 1,4
    assert segundo_orden(450, 450, dem, M)[2] == pytest.approx(1.45)
    assert momentos_diseno(450, 450, dem, M) is None


def test_razon_igual_a_1_4_se_acepta_c_10_10_2_1():
    dem = _dem(Mns=0.0, Ms=60.0, delta_s=RAZON_SEGUNDO_ORDEN_MAX)
    assert momentos_diseno(450, 450, dem, M) is not None


def test_razon_con_magnificacion_incluye_delta_ns_y_el_minimo_c_10_10_2_1_c_10_10_6_5():
    dem = _dem(P=1500.0, Mns=1.0, Ms=1.0, k_lu=4.0)                 # M2,mín gobierna: razón = δns
    mc, esb, razon = segundo_orden(400, 400, dem, M)
    m_min = 1500.0 * (15 + 0.03 * 400) / 1e3
    assert esb > 22 and razon == pytest.approx(mc[0] / m_min)


def test_contrato_rechaza_delta_s_mayor_que_1_5_c_10_10_7_3():
    with pytest.raises(ValidationError, match="C.10.10.7.3"):
        SolicitudColumnaConcreto(**{**COLUMNA, "delta_s": 1.6})
    SolicitudColumnaConcreto(**{**COLUMNA, "delta_s": 1.5})


def test_contrato_rechaza_k_menor_que_1_con_desplazamiento_c_10_10_7_2():
    with pytest.raises(ValidationError, match="C.10.10.7.2"):
        SolicitudColumnaConcreto(**{**COLUMNA, "delta_s": 1.2, "k": 0.8})
    SolicitudColumnaConcreto(**{**COLUMNA, "delta_s": 1.0, "k": 0.8})   # sin desplazamiento (Q ≤ 0,05): k ≤ 1 vale


def test_contrato_responde_error_si_el_segundo_orden_pasa_de_1_4_c_10_10_2_1():
    s = SolicitudColumnaConcreto(**{**COLUMNA, "delta_s": 1.45, "combinaciones": [
        dict(pu_kn=600, m_gravedad_sup_kn_m=0, m_gravedad_inf_kn_m=0, m_sismo_sup_kn_m=60, m_sismo_inf_kn_m=60,
             con_sismo=True)]})
    with pytest.raises(ValueError, match="C.10.10.2.1"):
        columna_contrato(s)


def test_caso_dentro_de_los_limites_no_cambia():
    r = columna_contrato(SolicitudColumnaConcreto(**COLUMNA))
    assert r.valor.factible
