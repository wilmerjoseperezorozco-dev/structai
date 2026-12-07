"""#559 P-01: Ve por capacidad (C.21.5.4.1) con el ejemplo de Wilmer (2026-12-07).

Viga b = 300, h = 500, d = 440 mm, f'c = 28, fy = 420 MPa, ln = 5,40 m.
Apoyos: superior 4#6 (1 136 mm²) ⇒ Mpr⁻ = 237,51 kN·m; inferior 3#6 (852 mm²) ⇒ Mpr⁺ = 182,80 kN·m
(bloque rectangular con 1,25·fy, sección simplemente reforzada:
 a⁻ = 1 136·525/(0,85·28·300) = 83,53 mm, Mpr⁻ = 596 400·(440 − 41,76) = 237,51 kN·m;
 a⁺ = 852·525/7 140 = 62,65 mm, Mpr⁺ = 447 300·(440 − 31,32) = 182,80 kN·m).
V sísmico = (237,51 + 182,80)/5,40 = 77,83 kN.
wu = 28,0 kN/m ⇒ Vg = 28·5,40/2 = 75,60 kN ⇒ Ve = 153,43 kN.
Estribos #3 de dos ramas (Av = 142 mm²), Vc = 0 (V sísmico ≥ Ve/2, C.21.5.4.2):
  s_req = 142·420·440/(153 430/0,75) = 128,3 mm.  Con Vg = 25 kN: Ve = 102,83 kN, s_req = 191,5 mm.
C.21.5.3.2: s ≤ mín(d/4 = 110; 8db = 152,8; 24dest = 228; 300) = 110 mm ⇒ en este ejemplo gobierna d/4 con
cualquiera de los dos Vg. Por eso Codex no veía cambios: además el campo V_gravedad no entraba en Ve.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.diseno_viga import DemandaViga, cortante_por_capacidad, disenar, separacion_requerida_mm
from src.viga import Materiales

AV = 142.0


def test_ejemplo_de_wilmer_ve_y_s_requerida():
    ve, vs, vg = cortante_por_capacidad(237.51, 182.80, 5.40, 28.0)
    assert vs == pytest.approx(77.835, abs=1e-3) and vg == pytest.approx(75.60) and ve == pytest.approx(153.43, abs=0.01)
    assert separacion_requerida_mm(ve, 0.0, AV, 420, 440) == pytest.approx(128.3, abs=0.05)
    ve25, _, _ = cortante_por_capacidad(237.51, 182.80, 5.40, 0.0, 25.0)
    assert ve25 == pytest.approx(102.83, abs=0.01)
    assert separacion_requerida_mm(ve25, 0.0, AV, 420, 440) == pytest.approx(191.4, abs=0.05)


def test_ve_lineal_en_vg_con_pendiente_uno():
    base = cortante_por_capacidad(237.51, 182.80, 5.40, 0.0, 0.0)[0]
    for vg in (10.0, 25.0, 75.6, 140.0):
        assert cortante_por_capacidad(237.51, 182.80, 5.40, 0.0, vg)[0] - base == pytest.approx(vg, abs=1e-12)
    # V_gravedad del análisis ahora influye: se toma la mayor entre ella y wu·ln/2
    assert cortante_por_capacidad(237.51, 182.80, 5.40, 28.0, 90.0)[2] == 90.0
    assert cortante_por_capacidad(237.51, 182.80, 5.40, 28.0, 25.0)[2] == pytest.approx(75.60)


def test_s_de_diseno_gobierna_d4_hasta_que_s_req_baja_de_d4():
    """En el motor: con s_req > d/4 la separación de confinamiento queda en d/4 (redondeada a 25 mm); al subir Vg hasta
    que s_req < d/4 el cortante gobierna y s baja. d = 500 − rec − 9,5 − 19,1/2 = 440 con rec = 40,95 mm."""
    m = Materiales(28.0, 420.0, 420.0)

    def s_conf(vg):
        dem = DemandaViga(luz_libre_m=5.4, M_neg_apoyo=150, M_pos_apoyo=75, M_pos_vano=80, V_max=60, V_gravedad=vg,
                          w_grav=0.0, V_centro=40)
        r = [x for x in disenar(300, 500, dem, "DES", m, recubrimiento=40.95, columna_c1=500, columna_c2=500)
             if x.dia == "6" and x.estribo_dia == "3"]
        return r[0].s_conf if r else None

    s_bajo, s_alto = s_conf(25.0), s_conf(75.6)
    assert s_bajo == s_alto == 100.0              # d/4 = 110 → 100 con el paso de 25 mm: gobierna la norma
    # Ojo: cuando V sísmico < Ve/2 vuelve Vc = 0,17·√28·300·440 = 118,7 kN (C.21.5.4.2), así que s_req no baja de d/4
    # hasta Vg ≈ 280 kN. Con Vg = 300: Ve ≈ 368 kN, Vs = 368/0,75 − 118,7 ≈ 372 kN, s_req ≈ 70,5 ⇒ s = 50 mm.
    s_muy_alto = s_conf(300.0)
    assert s_muy_alto == 50.0
