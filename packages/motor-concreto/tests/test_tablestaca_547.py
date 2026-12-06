"""#547 F1: tablestaca o pantalla con estratos y agua. Criterios V1–V4 preregistrados en el F0 de #547."""
import math

import numpy as np
import pytest

from src import excavacion_apuntalada as ap
from src import excavacion_contencion as vo
from src.excavacion_estabilidad import SueloExc
from src.tablestaca import (GAMMA_AGUA, CasoPantalla, Estrato, dimensionar_un_apoyo, dimensionar_voladizo,
                            seccion_acero, seccion_concreto)
from src.viga import Materiales

SUELOS = [(18.0, 0.0, 30.0, 0.0), (18.0, 5.0, 28.0, 10.0), (19.0, 0.0, 34.0, 15.0), (17.5, 8.0, 25.0, 0.0)]


@pytest.mark.parametrize("g,c,phi,q", SUELOS)
def test_v1_voladizo_reproduce_el_modulo_sin_agua(g, c, phi, q):
    h = 4.0
    viejo = vo.dimensionar_voladizo(SueloExc(g, c, phi), h, q, 1.5, 20.0, 0.0, factor_longitud=1.2)
    nuevo = dimensionar_voladizo(CasoPantalla((Estrato(30.0, g, c, phi),), h, q), 1.5, factor_longitud=1.2)
    assert nuevo.empotramiento_m == pytest.approx(viejo.empotramiento_m, rel=0.005)
    assert nuevo.momento_max_knm_por_m == pytest.approx(viejo.momento_max_knm_por_m, rel=0.005)


@pytest.mark.parametrize("g,c,phi,q", SUELOS)
def test_v1_un_apoyo_reproduce_el_modulo_sin_agua(g, c, phi, q):
    h, a = 6.0, 1.0
    viejo = ap.dimensionar_apuntalada(SueloExc(g, c, phi), h, a, q, 1.5, factor_longitud=1.0)
    nuevo = dimensionar_un_apoyo(CasoPantalla((Estrato(30.0, g, c, phi),), h, q), a, 1.5, factor_longitud=1.0)
    assert nuevo.empotramiento_m == pytest.approx(viejo.empotramiento_m, rel=0.005)
    assert nuevo.momento_max_knm_por_m == pytest.approx(viejo.momento_max_knm_por_m, rel=0.005)
    assert nuevo.reaccion_apoyo_kn_por_m == pytest.approx(viejo.reaccion_apoyo_kn_por_m, rel=0.005)


def test_v2_voladizo_cierre_cubico():
    ka, kp, fs, h = 1 / 3, 3.0, 1.5, 5.0
    esperado = h / ((kp / (ka * fs)) ** (1 / 3) - 1.0)
    r = dimensionar_voladizo(CasoPantalla((Estrato(30.0, 18.0, 0.0, 30.0),), h), fs, factor_longitud=1.0)
    assert r.empotramiento_calculado_m == pytest.approx(esperado, rel=0.01)


def test_v2_un_apoyo_cierre_polinomico():
    # Σ M_apoyo = 0: Ka γ ∫0^{H+D} z (z − a) dz = (Kp/FS) γ ∫_H^{H+D} (z − H)(z − a) dz  (arena, q = 0)
    ka, kp, fs, h, a = 1 / 3, 3.0, 1.5, 6.0, 1.0
    k = kp / fs

    def f(d):
        L = h + d
        act = ka * (L**3 / 3 - a * L**2 / 2)
        pas = k * (d**3 / 3 + (h - a) * d**2 / 2)
        return act - pas
    from scipy.optimize import brentq
    esperado = brentq(f, 1e-6, 50.0)
    r = dimensionar_un_apoyo(CasoPantalla((Estrato(30.0, 18.0, 0.0, 30.0),), h), a, fs, factor_longitud=1.0)
    assert r.empotramiento_calculado_m == pytest.approx(esperado, rel=0.01)


ESTRATOS = (Estrato(2.0, 17.0, 0.0, 30.0, 19.0), Estrato(3.0, 18.0, 10.0, 24.0, 19.5), Estrato(30.0, 19.0, 0.0, 34.0, 20.0))


@pytest.mark.parametrize("nf_a,nf_p", [(1.0, 5.0), (0.5, 4.0), (None, None), (2.5, 2.5)])
def test_v3_equilibrio_con_agua_y_estratos(nf_a, nf_p):
    caso = CasoPantalla(ESTRATOS, 4.0, 10.0, nf_a, nf_p)
    v = dimensionar_voladizo(caso, 1.5, factor_longitud=1.0)
    u = dimensionar_un_apoyo(caso, 1.0, 1.5, factor_longitud=1.0)
    assert not v.sin_solucion and not u.sin_solucion
    # voladizo: la suma de momentos respecto de la punta es cero (el cortante en la punta queda sin equilibrar: método simplificado)
    assert abs(v.residuo_momentos_knm_por_m) < 1e-6                 # criterio V3 preregistrado: absoluto
    # un apoyo: fuerzas y momentos cierran
    assert abs(u.residuo_fuerzas_kn_por_m) < 1e-6
    assert abs(u.residuo_momentos_knm_por_m) < 1e-6


def test_v4_agua_al_mismo_nivel_equivale_a_suelo_sumergido():
    h = 4.0
    con_agua = CasoPantalla((Estrato(4.0, 18.0, 0.0, 30.0), Estrato(30.0, 18.0, 0.0, 30.0, 20.0)), h, 0.0, h, h)
    sumergido = CasoPantalla((Estrato(4.0, 18.0, 0.0, 30.0), Estrato(30.0, 20.0 - GAMMA_AGUA, 0.0, 30.0)), h)
    for f in (lambda c: dimensionar_voladizo(c, 1.5, factor_longitud=1.0),
              lambda c: dimensionar_un_apoyo(c, 1.0, 1.5, factor_longitud=1.0)):
        a, b = f(con_agua), f(sumergido)
        assert a.empotramiento_m == pytest.approx(b.empotramiento_m, rel=1e-6)
        assert a.momento_max_knm_por_m == pytest.approx(b.momento_max_knm_por_m, rel=1e-6)
    assert dimensionar_voladizo(con_agua, 1.5, factor_longitud=1.0).empuje_agua_neto_kn_por_m == pytest.approx(0.0, abs=1e-9)


def test_agua_desbalanceada_pide_mas_empotramiento_y_momento():
    seco = CasoPantalla(ESTRATOS, 4.0)
    mojado = CasoPantalla(ESTRATOS, 4.0, 0.0, 1.0, 4.0)
    a, b = dimensionar_voladizo(seco, 1.5, factor_longitud=1.0), dimensionar_voladizo(mojado, 1.5, factor_longitud=1.0)
    assert b.empotramiento_m > a.empotramiento_m and b.momento_max_knm_por_m > a.momento_max_knm_por_m
    assert b.empuje_agua_neto_kn_por_m > 0


def test_no_drenado_con_agua_tiene_solucion_y_la_grieta_llena_empuja():
    # φ = 0: sin agua la grieta de tracción no empuja; con agua la grieta se llena y el activo nunca baja de u.
    # Debajo de la grieta el activo es el mismo (σ'v + u = σv total).
    arc = (Estrato(30.0, 18.0, 40.0, 0.0, 18.0),)
    from src.tablestaca import _presiones
    a = CasoPantalla(arc, 5.0, 10.0)
    b = CasoPantalla(arc, 5.0, 10.0, 0.0, 5.0)
    assert not dimensionar_un_apoyo(b, 1.0, 1.5, factor_longitud=1.0).sin_solucion
    za, aa, pa, _, _ = _presiones(a, 4.0, 1.5)
    zb, ab, pb, ub, _ = _presiones(b, 4.0, 1.5)
    assert np.all(ab >= ub - 1e-9)
    # con agua el activo es máx(σv total + q − 2Su, u): coincide con el caso sin agua donde σ'v + q − 2Su > 0
    bajo = za > (2 * 40.0 - 10.0) / (18.0 - GAMMA_AGUA) + 1e-6
    assert np.allclose(aa[bajo], ab[bajo]) and np.allclose(pa, pb)
    assert np.allclose(ab, np.maximum(18.0 * zb + 10.0 - 80.0, ub))


def test_no_drenado_cierre_analitico_un_apoyo():
    # φ = 0: activo 18z + q − 2Su, pasivo 18(z − H) + 2Su/FS. Σ M_apoyo = 0 resuelto aparte.
    from scipy.optimize import brentq
    g, su, q, fs, h, a = 18.0, 40.0, 10.0, 1.5, 5.0, 1.0
    z0 = (2 * su - q) / g                                        # grieta: el activo empieza en z0

    def f(d):
        L = h + d
        zz = np.linspace(z0, L, 200001)
        act = np.trapezoid((g * zz + q - 2 * su) * (zz - a), zz)
        zp = np.linspace(h, L, 200001)
        pas = np.trapezoid((g * (zp - h) + 2 * su / fs) * (zp - a), zp)
        return act - pas
    esperado = brentq(f, 1e-3, 50.0)
    r = dimensionar_un_apoyo(CasoPantalla((Estrato(30.0, g, su, 0.0),), h, q), a, fs, factor_longitud=1.0)
    assert r.empotramiento_calculado_m == pytest.approx(esperado, rel=0.005)


def test_razon_de_momentos_y_secciones():
    r = dimensionar_voladizo(CasoPantalla((Estrato(30.0, 18.0, 0.0, 30.0),), 4.0), 1.5, factor_longitud=1.2)
    assert r.razon_momentos_sin_reducir > 1.5          # con pasivo sin reducir y D ampliado, más de FS
    s = seccion_acero(r, 250.0)
    assert s.modulo_requerido_cm3_por_m == pytest.approx(1.6 * r.momento_max_knm_por_m * 1e3 / (0.9 * 250.0), rel=1e-12)
    fr = seccion_concreto(r, 400.0, Materiales(fc=28.0, fy=420.0))
    assert fr.mu_knm_m == pytest.approx(1.6 * r.momento_max_knm_por_m)


def test_sin_resistencia_pasiva_no_tiene_solucion():
    r = dimensionar_voladizo(CasoPantalla((Estrato(30.0, 18.0, 0.0, 0.0),), 4.0), 1.5, factor_longitud=1.0)
    assert r.sin_solucion
