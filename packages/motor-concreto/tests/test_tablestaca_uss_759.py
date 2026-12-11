"""#759: tablestaca en voladizo contra un ejemplo publicado.

Fuente: USS Steel Sheet Piling Design Manual (United States Steel, 1984; reimpreso por FHWA), ejemplo «Cantilevered sheet
pile wall — granular soil», pp. 86–90. Datos: H = 14 ft, γ = 115 pcf sobre el fondo y γ' = 65 pcf bajo él (agua al nivel del
fondo a ambos lados), Ka = 0,27 y Kp = 6,56 (espiral logarítmica, δ/φ = −0,5). El manual reporta un momento máximo de
≈ 26 000 lb·ft/ft con el cortante nulo a 4,0 ft bajo el fondo, calculado con el diagrama de equilibrio, y luego aumenta
el empotramiento entre 20 y 40 % como margen (en el ejemplo, +28,5 %).

El motor calcula Ka y Kp por Rankine; aquí se imponen los del ejemplo sustituyendo `tan` solo en el módulo, durante la
prueba. El momento máximo coincide entre el método convencional del manual y el simplificado del motor porque ocurre
sobre el punto de cortante nulo; el empotramiento de equilibrio NO es comparable (métodos distintos) y se verifica contra
la ecuación de momentos respecto de la punta resuelta aparte.
"""
import math
import types

import numpy as np
import pytest
from scipy.optimize import brentq

import src.tablestaca as t

KA, KP = 0.27, 6.56
FT = 0.3048
PCF = 0.157087                                  # 1 pcf en kN/m³
KNM_A_LBFT = 1000.0 / 4.44822                   # 1 kN·m/m = 224,809 lb·ft/ft (el «por metro»/«por pie» se cancela con m→ft)
H_FT, G1, GE = 14.0, 115.0, 65.0


@pytest.fixture
def coeficientes_del_ejemplo(monkeypatch):
    shim = types.SimpleNamespace(**{k: getattr(np, k) for k in dir(np) if not k.startswith("__")})
    shim.tan = lambda x: np.where(np.asarray(x) < math.pi / 4, math.sqrt(KA), math.sqrt(KP))
    monkeypatch.setattr(t, "np", shim)


def _caso():
    h = H_FT * FT
    return t.CasoPantalla((t.Estrato(h, G1 * PCF, 0.0, 35.0, GE * PCF + t.GAMMA_AGUA),), h, 0.0, h, h)


def _momento_manual_lbft():
    """Procedimiento del manual (p. 88–89) con sus datos, en unidades inglesas."""
    pa1 = G1 * H_FT * KA
    y = pa1 / (GE * (KP - KA))
    p1, p2 = pa1 * H_FT / 2, pa1 * y / 2
    x = math.sqrt(2 * (p1 + p2) / (GE * (KP - KA)))
    return p1 * (H_FT / 3 + y + x) + p2 * (2 * y / 3 + x) - GE * (KP - KA) * x ** 3 / 6, x


def test_momento_maximo_coincide_con_el_ejemplo_uss(coeficientes_del_ejemplo):
    r = t.dimensionar_voladizo(_caso(), 1.0, factorizar="kp", factor_longitud=1.0)
    m_motor = r.momento_max_knm_por_m * KNM_A_LBFT
    m_manual, x = _momento_manual_lbft()
    assert x == pytest.approx(4.0, abs=0.01)                     # cortante nulo a 4,0 ft bajo el fondo, como el manual
    assert m_motor == pytest.approx(m_manual, rel=1e-3)          # 26 334 lb·ft/ft
    assert m_motor == pytest.approx(26_000, rel=0.02)            # valor redondeado que publica el manual


def test_empotramiento_de_equilibrio_del_metodo_simplificado(coeficientes_del_ejemplo):
    def momento_punta(d):                                        # ΣM respecto de la punta, lb·ft/ft, resuelto aparte
        pa1 = G1 * H_FT * KA
        act_sobre = pa1 * H_FT / 2 * (d + H_FT / 3)
        act_bajo = pa1 * d * d / 2 + GE * KA * d ** 3 / 6
        pas = GE * KP * d ** 3 / 6
        return pas - act_sobre - act_bajo
    d_ft = brentq(momento_punta, 1.0, 40.0)
    r = t.dimensionar_voladizo(_caso(), 1.0, factorizar="kp", factor_longitud=1.0)
    assert r.empotramiento_calculado_m / FT == pytest.approx(d_ft, rel=1e-4)
    assert d_ft < 10.5                                           # el convencional del manual da 10,5 ft: métodos distintos


def test_margen_del_manual_no_cambia_el_momento(coeficientes_del_ejemplo):
    base = t.dimensionar_voladizo(_caso(), 1.0, factorizar="kp", factor_longitud=1.0)
    ampliada = t.dimensionar_voladizo(_caso(), 1.0, factorizar="kp", factor_longitud=1.285)   # +28,5 % como el ejemplo
    assert ampliada.empotramiento_m == pytest.approx(1.285 * base.empotramiento_calculado_m)
    assert ampliada.momento_max_knm_por_m == pytest.approx(base.momento_max_knm_por_m)
    assert ampliada.empotramiento_diagrama_m == pytest.approx(base.empotramiento_calculado_m)
