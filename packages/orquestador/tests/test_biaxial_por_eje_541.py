"""#541 F1 paso 1: la flexión biaxial del edificio 3D usa una curva por eje (antes, la de (h, b) para los dos).

Referencias:
- para secciones cuadradas, la fórmula anterior escrita aquí (el resultado debe ser idéntico);
- para rectangulares, `motor_concreto.columna_biaxial`, que es independiente: superficie exacta con eje neutro inclinado.
"""
import importlib
import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src import diseno_edificio_3d as de

_col = de._col
_bx = importlib.import_module("motor_concreto.columna_biaxial")
MAT = SimpleNamespace(fc=28.0, fy=420.0, fyt=420.0)
REC = 40.0


def _dem(P, M):
    """Demanda corta (sin magnificación apreciable): momentos en los dos extremos iguales, sin sismo."""
    P = np.asarray(P, float)
    M = np.asarray(M, float)
    return _col.DemandaColumna(P=P, M_ns=np.stack([M, -M], axis=-1), M_s=np.zeros((len(P), 2)), V=0.0, V_sismo=0.0,
                               delta_s=1.0, k_lu_max_m=0.5, lu_min_m=2.5, lu_max_m=2.5, beta_dns=0.6, nudos=())


def _viejo(d, por_eje):
    cv = _col.curva(d.h, d.b, d.n_cara, d.dia, d.estribo, REC, MAT.fc, MAT.fy)
    mx = _col.momentos_diseno(d.h, d.b, por_eje["x"], MAT)
    my = _col.momentos_diseno(d.h, d.b, por_eje["y"], MAT)
    phi = _col.phi_mn_arr(cv, por_eje["x"].P)
    r = (mx[0] + my[0]) / phi
    return float(np.nanmax(np.where(np.isnan(phi), np.inf, r)))


def test_cuadrada_identica_a_la_formula_anterior():
    d = SimpleNamespace(h=500.0, b=500.0, n_cara=4, dia="7", estribo="3")
    P = [800.0, 1500.0, 2500.0]
    por_eje = {"x": _dem(P, [120.0, 200.0, 90.0]), "y": _dem(P, [60.0, 150.0, 180.0])}
    assert de._biaxial(d, por_eje, MAT, REC) == pytest.approx(_viejo(d, por_eje), rel=1e-12)


def test_rectangular_el_eje_debil_ya_no_usa_la_curva_fuerte():
    """300 (y) × 600 (x), solo flexión del sismo en Y, que dobla el lado de 300: la fórmula anterior usaba la curva del
    peralte de 600 y daba una razón mucho menor (no conservadora)."""
    d = SimpleNamespace(h=600.0, b=300.0, n_cara=4, dia="6", estribo="3")
    P = [600.0]
    por_eje = {"x": _dem(P, [0.0]), "y": _dem(P, [80.0])}
    nuevo, viejo = de._biaxial(d, por_eje, MAT, REC), _viejo(d, por_eje)
    assert nuevo > 1.6 * viejo


def _exacto(d, P, mx, my):
    """columna_biaxial: b = lado en x (= d.h), h = lado en y (= d.b); Mux dobla a lo largo de y (= sismo en Y)."""
    s = _bx.SolicitudColumnaBiaxial(b_mm=d.h, h_mm=d.b, barras_cara_b=d.n_cara, barras_cara_h=d.n_cara, barra=d.dia,
                                    estribo=d.estribo, recubrimiento_mm=REC, fc_mpa=MAT.fc, fy_mpa=MAT.fy,
                                    combinaciones=[{"pu_kn": P, "mux_kn_m": my, "muy_kn_m": mx}])
    return _bx.columna_biaxial(s).valor.combinaciones[0]


@pytest.mark.parametrize("eje", ["x", "y"])
def test_capacidad_uniaxial_coincide_con_la_superficie_exacta(eje):
    """Con un solo momento, φMn de la curva del eje debe coincidir (±3 %) con la capacidad exacta en esa dirección."""
    d = SimpleNamespace(h=600.0, b=300.0, n_cara=4, dia="6", estribo="3")
    P = 900.0
    peralte, ancho = (d.h, d.b) if eje == "x" else (d.b, d.h)
    phi_mn = float(_col.phi_mn_arr(_col.curva(peralte, ancho, d.n_cara, d.dia, d.estribo, REC, MAT.fc, MAT.fy),
                                   np.array([P]))[0])
    ex = _exacto(d, P, 100.0 if eje == "x" else 0.0, 100.0 if eje == "y" else 0.0)
    assert phi_mn == pytest.approx(ex.phi_mn_direccion_kn_m, rel=0.03)


@pytest.mark.parametrize("P,ang", [(500.0, 20.0), (900.0, 45.0), (1400.0, 70.0), (300.0, 85.0)])
def test_contorno_lineal_es_conservador_frente_al_exacto(P, ang):
    """Si el contorno lineal por eje dice r ≤ 1, la superficie exacta también cumple."""
    d = SimpleNamespace(h=600.0, b=300.0, n_cara=4, dia="6", estribo="3")
    ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    r1 = de._biaxial(d, {"x": _dem([P], [ux]), "y": _dem([P], [uy])}, MAT, REC)     # razón por kN·m de demanda
    k = 0.98 / r1                                                                   # demanda con r = 0,98
    assert de._biaxial(d, {"x": _dem([P], [k * ux]), "y": _dem([P], [k * uy])}, MAT, REC) == pytest.approx(0.98, rel=1e-6)
    assert _exacto(d, P, k * ux, k * uy).relacion <= 1.0
