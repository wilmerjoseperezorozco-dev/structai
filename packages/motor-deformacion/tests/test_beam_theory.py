"""Tests de teoría de vigas — validados contra fórmulas de libro de texto
(Timoshenko & Gere, Hibbeler) y verificación cruzada con el solver BVP general."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src import beam_theory as bt
from src.models import CondicionApoyo

E = 200e9   # Pa, acero
I = 8.5e-6  # m4
EI = E * I
L = 4.0
P = 10_000.0
w = 5_000.0

TOL = 1e-9


def test_cantilever_puntual_en_la_punta():
    r = bt.cantilever_puntual(P, L, L, EI)
    assert abs(r.deflexion_max - P * L ** 3 / (3 * EI)) / r.deflexion_max < TOL
    assert abs(r.momento_max - P * L) / r.momento_max < TOL
    assert abs(r.cortante_max - P) / r.cortante_max < TOL


def test_cantilever_udl():
    r = bt.cantilever_udl(w, L, EI)
    assert abs(r.deflexion_max - w * L ** 4 / (8 * EI)) / r.deflexion_max < TOL
    assert abs(r.momento_max - w * L ** 2 / 2) / r.momento_max < TOL
    assert abs(r.cortante_max - w * L) / r.cortante_max < TOL


def test_simple_puntual_centrado():
    r = bt.simple_puntual(P, L / 2, L, EI)
    assert abs(r.deflexion_max - P * L ** 3 / (48 * EI)) / r.deflexion_max < TOL
    assert abs(r.momento_max - P * L / 4) / r.momento_max < TOL


def test_simple_udl():
    r = bt.simple_udl(w, L, EI)
    assert abs(r.deflexion_max - 5 * w * L ** 4 / (384 * EI)) / r.deflexion_max < TOL
    assert abs(r.momento_max - w * L ** 2 / 8) / r.momento_max < TOL
    assert abs(r.cortante_max - w * L / 2) / r.cortante_max < TOL


def test_fixfix_puntual_centrado():
    r = bt.empotrada_empotrada_puntual(P, L, EI)
    assert abs(r.deflexion_max - P * L ** 3 / (192 * EI)) / r.deflexion_max < TOL
    assert abs(r.momento_max - P * L / 8) / r.momento_max < TOL


def test_fixfix_udl():
    r = bt.empotrada_empotrada_udl(w, L, EI)
    assert abs(r.deflexion_max - w * L ** 4 / (384 * EI)) / r.deflexion_max < TOL
    assert abs(r.momento_max - w * L ** 2 / 12) / r.momento_max < TOL  # momento en el empotramiento


def test_solver_general_coincide_con_formulas_cerradas_cantilever_udl():
    r_cerrado = bt.cantilever_udl(w, L, EI)
    r_general = bt.resolver_general(lambda x: w, L, EI, CondicionApoyo.CANTILEVER)
    assert abs(r_general.deflexion_max - r_cerrado.deflexion_max) / r_cerrado.deflexion_max < 1e-4
    assert abs(r_general.momento_max - r_cerrado.momento_max) / r_cerrado.momento_max < 1e-4


def test_solver_general_coincide_con_formulas_cerradas_simple_udl():
    r_cerrado = bt.simple_udl(w, L, EI)
    r_general = bt.resolver_general(lambda x: w, L, EI, CondicionApoyo.SIMPLE)
    assert abs(r_general.deflexion_max - r_cerrado.deflexion_max) / r_cerrado.deflexion_max < 1e-4


def test_solver_general_coincide_con_formulas_cerradas_fixfix_udl():
    r_cerrado = bt.empotrada_empotrada_udl(w, L, EI)
    r_general = bt.resolver_general(lambda x: w, L, EI, CondicionApoyo.EMPOTRADA_EMPOTRADA)
    assert abs(r_general.deflexion_max - r_cerrado.deflexion_max) / r_cerrado.deflexion_max < 1e-4


def test_propped_cantilever_udl_contra_valor_de_referencia():
    """Viga empotrada-apoyada, UDL: v_max ≈ wL⁴/(184.6·EI) (Roark's Formulas for Stress and Strain)."""
    r = bt.resolver_general(lambda x: w, L, EI, CondicionApoyo.EMPOTRADA_APOYADA)
    v_ref = w * L ** 4 / (184.6 * EI)
    assert abs(r.deflexion_max - v_ref) / v_ref < 5e-3
    m_ref = w * L ** 2 / 8  # momento en el empotramiento
    assert abs(r.momento_max - m_ref) / m_ref < 1e-3


def test_superposicion_es_aditiva():
    r1 = bt.cantilever_puntual(P, L, L, EI)
    r2 = bt.cantilever_udl(w, L, EI)
    rs = bt.superponer([r1, r2], L)
    assert abs(rs.deflexion_max - (r1.deflexion_max + r2.deflexion_max)) < 1e-9
    assert abs(rs.v(L / 2) - (r1.v(L / 2) + r2.v(L / 2))) < 1e-12


# ── #972: carga puntual exacta en empotrada-empotrada y empotrada-apoyada ─────────────────────────────────────────
import math as _m
import pytest as _pt

P_, L_, EI_ = 10_000.0, 6.0, 2.0e7


def test_empotrada_puntual_centrada_coincide_con_la_forma_simetrica():
    a = bt.empotrada_empotrada_puntual_a(P_, L_ / 2, L_, EI_)
    s = bt.empotrada_empotrada_puntual(P_, L_, EI_)
    for x in (0.7, 1.5, 3.0, 4.2):
        assert a.v(x) == _pt.approx(s.v(x), rel=1e-12)
        assert a.M(x) == _pt.approx(s.M(x), rel=1e-12, abs=1e-6)


def test_empotrada_puntual_excentrica_momentos_y_compatibilidad():
    a, b = 2.0, 4.0
    r = bt.empotrada_empotrada_puntual_a(P_, a, L_, EI_)
    assert r.M(0.0) == _pt.approx(-P_ * a * b ** 2 / L_ ** 2)
    assert r.M(L_) == _pt.approx(-P_ * a ** 2 * b / L_ ** 2)
    assert r.v(0.0) == 0 and abs(r.v(L_)) < 1e-15
    h = 1e-6                                                     # giros nulos en los empotramientos
    assert abs(r.v(h) / h) < 1e-6 and abs(r.v(L_ - h) / h) < 1e-6
    assert r.V(a - 1e-9) - r.V(a + 1e-9) == _pt.approx(P_)       # salto de cortante igual a P
    # continuidad de la elástica en la carga (las dos ramas)
    assert r.v(a - 1e-9) == _pt.approx(r.v(a + 1e-9), rel=1e-6)


def test_empotrada_apoyada_puntual_centrada_valores_de_tabla():
    r = bt.empotrada_apoyada_puntual(P_, L_ / 2, L_, EI_)
    assert r.M(0.0) == _pt.approx(-3 * P_ * L_ / 16)               # momento de empotramiento 3PL/16
    assert r.V(L_ - 1e-9) == _pt.approx(-5 * P_ / 16)              # reacción del apoyo 5P/16
    assert r.momento_max == _pt.approx(3 * P_ * L_ / 16)
    assert r.deflexion_max == _pt.approx(P_ * L_ ** 3 / (48 * _m.sqrt(5) * EI_), rel=1e-4)
    h = 1e-6
    assert abs(r.v(h) / h) < 1e-6 and abs(r.v(L_)) < 1e-12 and abs(r.M(L_)) < 1e-9


@_pt.mark.parametrize("a", [1.0, 2.5, 4.8])
def test_empotrada_apoyada_excentrica_reaccion_de_tabla_y_elastica_integrada(a):
    import numpy as _np
    r = bt.empotrada_apoyada_puntual(P_, a, L_, EI_)
    # Reacción del apoyo simple (carga a distancia a del empotramiento): R = P·a²·(3L − a)/(2L³)
    assert -r.V(L_ - 1e-9) == _pt.approx(P_ * a ** 2 * (3 * L_ - a) / (2 * L_ ** 3), rel=1e-12)
    # Referencia independiente: v'' = −M/EI integrada dos veces desde el empotramiento (v = v' = 0 en x = 0)
    xs = _np.linspace(0, L_, 60001)
    k = _np.array([-r.M(x) / EI_ for x in xs])
    th = _np.concatenate([[0.0], _np.cumsum((k[1:] + k[:-1]) / 2 * _np.diff(xs))])
    vv = _np.concatenate([[0.0], _np.cumsum((th[1:] + th[:-1]) / 2 * _np.diff(xs))])
    assert abs(vv[-1]) < 1e-6 * r.deflexion_max                  # llega a cero en el apoyo: compatibilidad
    for x in (0.5, a, 3.7, 5.5):
        assert r.v(x) == _pt.approx(float(_np.interp(x, xs, vv)), rel=1e-5)


def test_engine_no_usa_el_parche_para_cargas_puntuales():
    import inspect
    from src import engine
    assert "L / 400" not in inspect.getsource(engine)
