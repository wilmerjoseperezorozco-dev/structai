"""#487: con Pu,máx ≤ Ag·f'c/10 el elemento se detalla también con las reglas de viga (C.21.3.2 en DMO, C.21.6.1 en DES):
ρ de cada cara entre ρmín (C.10-3) y 0,025, zona confinada ≥ 2h con s ≤ mín(d/4; 8db; 24dest; 300), s ≤ d/2 fuera."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src.columna import RHO_MAX_VIGA, SeccionColumna, axial_bajo, disenar_columna
from src.contrato_elementos import SolicitudColumnaConcreto, columna_contrato
from src.viga import AREA_MM2, DIAMETRO_MM

from test_columna import M, _dem
from test_contrato_elementos import COLUMNA

UMBRAL = 0.1 * 500 * 500 * M.fc / 1000                    # 700 kN para 500×500 con f'c = 28


def _v(d, norma):
    return [v for v in d.verificaciones if v.norma == norma]


def test_umbral_ag_fc_sobre_10_c_21_3_2_c_21_6_1():
    assert axial_bajo(500, 500, _dem(P=(UMBRAL,)), M)
    assert not axial_bajo(500, 500, _dem(P=(UMBRAL + 1,)), M)


def test_varias_columnas_basta_una_con_axial_bajo_c_21_3_2():
    dem = _dem(P=(1500.0,), pu_max_por_columna=np.array([1500.0, 400.0]))
    assert axial_bajo(500, 500, dem, M)


@pytest.mark.parametrize("nivel,norma", [("DMO", "C.21.3.4.3"), ("DES", "C.21.5.2.1")])
def test_axial_bajo_cumple_reglas_de_viga_c_21_3_4_3_c_21_5_2_1_c_21_5_3_2(nivel, norma):
    kw = dict(mnb_int=80.0, mnb_ext=40.0) if nivel == "DES" else {}
    r = disenar_columna(500, 500, _dem(P=(400.0,)), nivel, M, **kw)
    assert r
    rho_min = max(0.25 * math.sqrt(M.fc) / M.fy, 1.4 / M.fy)
    for d in r:
        sec = SeccionColumna(d.h, d.b, d.n_cara, d.dia, d.estribo)
        dv = d.h - sec.d_borde
        assert rho_min - 1e-12 <= d.n_cara * AREA_MM2[d.dia] / (d.b * dv) <= RHO_MAX_VIGA and _v(d, norma)
        assert d.lo_mm >= 2 * d.h - 1e-9                                        # C.21.3.4.6 / C.21.5.3.1
        assert d.s_conf <= min(dv / 4, 8 * DIAMETRO_MM[d.dia], 24 * DIAMETRO_MM[d.estribo], 300.0) + 1e-9
        assert d.s_fuera <= dv / 2 + 1e-9                                       # C.21.3.4.8 / C.21.5.3.4


def test_axial_alto_no_cambia():
    a = disenar_columna(500, 500, _dem(P=(1500.0,)), "DMO", M)
    b = disenar_columna(500, 500, _dem(P=(1500.0,), pu_max_por_columna=np.array([1500.0])), "DMO", M)
    assert a and [(d.n_cara, d.dia, d.estribo, d.s_conf, d.s_fuera, d.lo_mm) for d in a] == \
        [(d.n_cara, d.dia, d.estribo, d.s_conf, d.s_fuera, d.lo_mm) for d in b]
    assert all(d.lo_mm < 2 * 500 for d in a)


def test_dmi_no_aplica_reglas_de_viga():
    assert all(not _v(d, "C.21.3.4.3") for d in disenar_columna(500, 500, _dem(P=(400.0,)), "DMI", M))


def test_contrato_avisa_axial_bajo_c_21_3_2():
    comb = [dict(pu_kn=300, m_gravedad_sup_kn_m=20, m_gravedad_inf_kn_m=-15, m_sismo_sup_kn_m=60, m_sismo_inf_kn_m=-60,
                 con_sismo=True)]
    r = columna_contrato(SolicitudColumnaConcreto(**{**COLUMNA, "nivel": "DMO", "combinaciones": comb}))
    assert any("C.21.3.2" in a for a in r.advertencias)


def test_contrato_advierte_luz_libre_menor_que_4d_c_21_5_1_2():
    """C.21.5.1.2 es condición de alcance: no filtra, se advierte (decisión declarada en #487)."""
    comb = [dict(pu_kn=400, m_gravedad_sup_kn_m=20, m_gravedad_inf_kn_m=-15, m_sismo_sup_kn_m=80, m_sismo_inf_kn_m=-80,
                 con_sismo=True)]
    nudo = dict(interior=True, suma_mnb_kn_m=100.0, pu_columna_superior_kn=[200.0])
    s = SolicitudColumnaConcreto(**{**COLUMNA, "h_mm": 750, "b_mm": 750, "nivel": "DES", "luz_libre_m": 2.35,
                                    "combinaciones": comb, "nudo": nudo})
    r = columna_contrato(s)
    assert r.valor.factible and any("C.21.5.1.2" in a for a in r.advertencias)
