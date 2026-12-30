"""Encepado de 4 pilotes con el verificador 3D, contra cálculo a mano.

Pilotes de 600 mm en cuadrado de 1,8 m (a ±0,9 m), h = 1 000, empotramiento 100, tensor de 200 y nodo superior de
200 mm, columna 500 × 500, f'c = 28 MPa, fy = 420.
  z0 = 0,1 + 0,1 = 0,2 m; z = 0,9 − 0,2 = 0,7 m; distancia horizontal pilote–columna = 0,9·√2 = 1,27279 m;
  L = 1,45258 m, senθ = 0,481903, cosθ = 0,876221 (θ = 28,81°).
  Pu = 4 000 kN → R = 1 000 por pilote; C = 1 000/0,481903 = 2 075,1 kN;
  componente horizontal 1 000·1,27279/0,7 = 1 818,3 kN, que se reparte en x e y: T = 1 818,3/√2 = 1 285,7 kN
  (= 1 000·0,9/0,7, igual que el encepado de 2 pilotes con la misma separación).
  Ángulo puntal–tensor en el pilote: cos = 0,9/1,45258 = 0,6196 → 51,71° ≥ 25°.
  Áreas (supuesto declarado): Ap = 282 743 mm², dq = 531,74 mm;
    pilote: 282 743·0,481903 + 200·531,74·0,876221 = 229 438 mm²; fce = 0,85·0,60·28 = 14,28 (βs 0,60, βn 0,60)
      φFns = 0,75·14,28·229 438 = 2 457,3 kN ≥ 2 075,1
    columna: 62 500·0,481903 + 200·250·0,876221 = 73 930 mm²; fce = 14,28 (βs 0,60, βn 1,0)
      φFns = 791,8 kN < 2 075,1 → NO cumple; con Pu = 1 200 kN, C = 622,5 kN ≤ 791,8 → cumple.
  Cabeza del pilote (CTT): 0,75·0,85·0,60·28·282 743 = 3 028,2 kN; cara de la columna (CCC): 0,75·0,85·28·250 000
  = 4 462,5 kN.
  C.15.5.3: 1 272,8 mm ≤ 2·900 → se permite C-A; con separación 3,0 m: 2 121 mm > 1 800 → abstención.
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.puntal_tensor import AbstencionCatalogo  # noqa: E402
from src.puntal_tensor_3d import (Apoyo3D, Barra3D, Modelo3D, encepado_cuatro_pilotes,  # noqa: E402
                                  verificar_3d)


def caso(pu=4000, **kw):
    base = dict(separacion_x_m=1.8, separacion_y_m=1.8, h_mm=1000, diametro_pilote_mm=600, pu_kn=pu, columna_x_mm=500,
                columna_y_mm=500, ancho_tensor_mm=200, empotramiento_pilote_mm=100, fc_mpa=28)
    base.update(kw)
    return encepado_cuatro_pilotes(**base)


def _v(r, texto):
    return [v for v in r.verificaciones if texto in v.nombre]


def test_fuerzas_a_mano():
    p = caso()
    assert p.theta_grados == pytest.approx(math.degrees(math.atan2(0.7, 0.9 * math.sqrt(2))))
    r = verificar_3d(p.modelo)
    f = {(x.i, x.j): x.fuerza_kn for x in r.fuerzas}
    assert r.estado == "VERIFICADO"
    for k in ("P1", "P2", "P3", "P4"):
        assert f[(k, "C")] == pytest.approx(-2075.1, abs=0.1)
        assert r.reacciones_kn[k] == pytest.approx((0.0, 0.0, 1000.0), abs=1e-6)
    for t in (("P1", "P2"), ("P4", "P3"), ("P2", "P3"), ("P1", "P4")):
        assert f[t] == pytest.approx(1000 * 0.9 / 0.7)
    assert r.tipo_nodo["P1"] == "CTT" and r.tipo_nodo["C"] == "CCC"
    assert all(v.capacidad == pytest.approx(51.71, abs=0.01) for v in _v(r, "Ángulo"))


def test_resistencias_a_mano():
    r = verificar_3d(caso().modelo)
    assert _v(r, "extremo P1")[0].capacidad == pytest.approx(2457.3, abs=0.2)
    assert _v(r, "P1-C en el extremo C")[0].capacidad == pytest.approx(791.8, abs=0.1)
    assert _v(r, "apoyo P1")[0].capacidad == pytest.approx(3028.2, abs=0.1)
    assert _v(r, "carga C")[0].capacidad == pytest.approx(4462.5)
    assert not r.cumple_lo_verificado
    assert verificar_3d(caso(1200).modelo).cumple_lo_verificado
    assert any("C-A.5.3" in x for x in r.pendientes)


def test_tensor_con_area_declarada():
    r = verificar_3d(caso(1200, area_tensor_x_mm2=1000, area_tensor_y_mm2=1530).modelo)
    tx, ty = _v(r, "Tensor P1-P2")[0], _v(r, "Tensor P2-P3")[0]
    assert tx.capacidad == pytest.approx(0.75 * 1000 * 420 / 1e3) and tx.demanda == pytest.approx(385.71, abs=0.01)
    assert not tx.cumple and ty.cumple        # 315 < 385,7 ≤ 481,95


def test_abstencion_c15_5_3():
    a = caso(separacion_x_m=3.0, separacion_y_m=3.0)
    assert isinstance(a, AbstencionCatalogo) and a.norma == "C.15.5.3"


def test_hiperestatica_e_inestable_se_abstienen():
    m = caso().modelo
    hip = Modelo3D(m.nodos, m.barras, m.cargas, {**m.apoyos, "P3": Apoyo3D(("x", "z"), 1.0)}, m.fc_mpa)
    assert "isostática" in verificar_3d(hip).motivo_abstencion
    # nodo de la columna en el plano de los pilotes: la pirámide se aplana y no toma carga vertical (mecanismo)
    plano = {**m.nodos, "C": (0.0, 0.0, m.nodos["P1"][2])}
    r = verificar_3d(Modelo3D(plano, m.barras, m.cargas, m.apoyos, m.fc_mpa))
    assert r.estado == "ABSTENCION" and "inestable" in r.motivo_abstencion


def test_validaciones():
    with pytest.raises(ValueError):
        Modelo3D({"A": (0, 0, 0)}, (Barra3D("A", "B", "tensor"),), {}, {}, 28)
    with pytest.raises(ValueError):
        caso(ancho_tensor_mm=1700)


def test_tensor_sin_area_queda_pendiente_con_el_area_requerida():
    """#1203: sin área el tensor no se comparaba y el resultado no lo decía. T = 1 285,7 kN → 1 285 714/(0,75·420) = 4 082 mm²."""
    pend = [x for x in verificar_3d(caso().modelo).pendientes if "sin área declarada" in x]
    assert len(pend) == 4 and all("4082 mm²" in x for x in pend)
