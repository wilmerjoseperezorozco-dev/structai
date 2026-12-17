"""Extremo rebajado: subsistema con barras inclinadas y combinación con el colgante, contra cálculo a mano.

Datos del caso 3 de test_catalogo_f2a: h = 900, nariz 450, b = 300, Vu = 300, Nuc = 60 kN, apoyo a 150 mm con placa
de 150, rebaje de 300, colgante a 75 mm, tensores y cordón de 100 mm, f'c = 28 MPa.

Barras inclinadas (Vu2 = 150 kN, Nuc = 0): z1 = 0,45, z2 = 0,85, z4 = 0,05 m; x1 = 0,15, x8 = 0,15 + 0,80 = 0,95,
x9 = 1,75 m. En x = ℓd = 0,30 la barra a 45° está a z = 0,85 − 0,15 = 0,70 ≥ 0,45 (dentro de la nariz).
  Nodo 1: C17 = Vu2 = 150. Nodo 7: T78·sen45 = 150 → T78 = 212,13; C79 = T78·cos45 = 150.
  Nodo 8: C89·sen45 = T78·sen45 → C89 = 212,13; T8-10 = (T78 + C89)·cos45 = 300. Puntal 1-9: 0.
Colgante con Vu1 = 150 y Nuc = 60 (fórmulas del caso 3): T13 = 60 + 150·0,225/0,35 = 156,43;
  tanα = 0,45/0,35 → senα + cosα = 1,40334; C43 = 156,43/1,40334 = 111,47; colgante = 150 + 111,47·senα = 237,99.
Cara de apoyo con la reacción total: R = √(300² + 60²) = 305,94 kN;
  φFnn = 0,75·0,85·0,80·28·150·300 = 642,6 kN.
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.puntal_tensor import (extremo_rebajado, extremo_rebajado_barras_inclinadas,  # noqa: E402
                               extremo_rebajado_combinado, verificar)

BASE = dict(h_mm=900, h_nariz_mm=450, b_mm=300, vu_kn=300, nuc_kn=60, distancia_apoyo_mm=150, longitud_rebaje_mm=300,
            distancia_colgante_mm=75, ancho_apoyo_mm=150, ancho_tensor_nariz_mm=100, ancho_tensor_inferior_mm=100,
            profundidad_cordon_superior_mm=100, fc_mpa=28)


def _f(r):
    return {(x.i, x.j): x.fuerza_kn for x in r.fuerzas}


def inclinadas(**kw):
    base = {k: BASE[k] for k in ("h_mm", "h_nariz_mm", "b_mm", "distancia_apoyo_mm", "longitud_rebaje_mm",
                                 "ancho_apoyo_mm", "ancho_tensor_inferior_mm", "profundidad_cordon_superior_mm",
                                 "fc_mpa")}
    base.update(vu_kn=150)
    base.update(kw)
    return extremo_rebajado_barras_inclinadas(**base)


def test_barras_inclinadas_a_mano():
    p = inclinadas()
    assert p.modelo.nodos["8"] == pytest.approx((0.95, 0.05)) and p.modelo.nodos["9"] == pytest.approx((1.75, 0.85))
    r = verificar(p.modelo)
    f = _f(r)
    assert r.estado == "VERIFICADO"
    assert f[("1", "7")] == pytest.approx(-150.0)
    assert f[("7", "8")] == pytest.approx(150 * math.sqrt(2))
    assert f[("7", "9")] == pytest.approx(-150.0)
    assert f[("8", "9")] == pytest.approx(-150 * math.sqrt(2))
    assert f[("8", "10")] == pytest.approx(300.0)
    assert abs(f[("1", "9")]) < 1e-6
    assert any("Barra 1-9: fuerza nula" in x for x in r.pendientes)


def test_barra_que_no_cruza_la_esquina_se_rechaza():
    with pytest.raises(ValueError, match="no cruza la esquina"):
        inclinadas(distancia_apoyo_mm=100, longitud_rebaje_mm=700)       # en x = ℓd: 0,85 − 0,60 = 0,25 < 0,45


def test_combinado_a_mano():
    c = extremo_rebajado_combinado(0.5, **BASE)
    f1, f2 = _f(c.colgante), _f(c.inclinadas)
    assert f1[("1", "3")] == pytest.approx(156.43, abs=0.01)
    assert f1[("2", "4")] == pytest.approx(237.99, abs=0.01)
    assert f2[("7", "8")] == pytest.approx(212.13, abs=0.01)
    assert c.apoyo_combinado.demanda == pytest.approx(math.hypot(300, 60))
    assert c.apoyo_combinado.capacidad == pytest.approx(642.6)
    assert c.cumple_lo_verificado
    assert any("se superponen" in p for p in c.pendientes)


def test_repartir_alivia_el_colgante_que_solo_no_cumple():
    solo = verificar(extremo_rebajado(**{**BASE, "ancho_puntales_interiores_mm": 100}).modelo)
    comb = extremo_rebajado_combinado(0.5, **{**BASE, "ancho_puntales_interiores_mm": 100})
    assert not solo.cumple_lo_verificado and comb.cumple_lo_verificado


def test_fraccion_fuera_de_rango():
    for a in (0.0, 1.0, 1.2):
        with pytest.raises(ValueError):
            extremo_rebajado_combinado(a, **BASE)
