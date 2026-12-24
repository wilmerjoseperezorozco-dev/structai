"""F2a de #1203: verificador puntal-tensor (NSR-10 Apéndice C-A) y el caso de catálogo de viga alta, contra cálculo a mano.

Caso a mano: luz 3,0 m entre centros de apoyo, h = 1 200 mm, b = 400 mm, Pu = 1 000 kN en el centro, apoyos y placa de
300 mm, tensor de 200 mm (centroide a 100 mm) y nodo superior de 200 mm (a 100 mm del borde), f'c = 28 MPa, fy = 420 MPa.
  z = 1 200 − 100 − 100 = 1 000 mm; tanθ = 1,0 / 1,5 → θ = 33,69°, senθ = 0,5547, cosθ = 0,8321
  C = (Pu/2)/senθ = 500 / 0,5547 = 901,4 kN;  T = C·cosθ = 750,0 kN;  As,req = T/(φ·fy) = 750 000/(0,75·420) = 2 381 mm²
  Puntal en el apoyo: ws = 300·0,5547 + 200·0,8321 = 332,8 mm; fce = mín(0,85·0,60·28; 0,85·0,80·28) = 14,28 MPa
      φFns = 0,75·14,28·332,8·400 = 1 425,7 kN ≥ 901,4
  Puntal bajo la carga: ws = 150·0,5547 + 200·0,8321 = 249,6 mm; fce = mín(14,28; 0,85·1,0·28) = 14,28 MPa
      φFns = 0,75·14,28·249,6·400 = 1 069,3 kN ≥ 901,4
  Apoyo (CCT): φFnn = 0,75·0,85·0,80·28·300·400 = 1 713,6 kN ≥ 500;  placa (CCC): 0,75·0,85·28·300·400 = 2 142 kN ≥ 1 000
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.puntal_tensor import (Apoyo, Barra, ModeloPuntalTensor, verificar,  # noqa: E402
                               viga_alta_carga_concentrada)

TH = math.atan2(1.0, 1.5)


def caso(**kw):
    base = dict(luz_m=3.0, h_mm=1200, b_mm=400, pu_kn=1000, ancho_apoyo_mm=300, ancho_placa_mm=300, ancho_tensor_mm=200,
                fc_mpa=28)
    base.update(kw)
    return viga_alta_carga_concentrada(**base)


def _v(r, texto):
    return [v for v in r.verificaciones if texto in v.nombre]


def test_geometria_y_fuerzas_a_mano():
    p = caso()
    assert p.theta_grados == pytest.approx(math.degrees(TH)) and p.brazo_m == pytest.approx(1.0)
    r = verificar(p.modelo)
    assert r.estado == "VERIFICADO"
    f = {(x.i, x.j): x for x in r.fuerzas}
    C = 500 / math.sin(TH)
    assert f[("A", "C")].fuerza_kn == pytest.approx(-C, rel=1e-9) and f[("B", "C")].fuerza_kn == pytest.approx(-C, rel=1e-9)
    assert f[("A", "B")].fuerza_kn == pytest.approx(750.0, rel=1e-9)
    assert f[("A", "B")].area_acero_requerida_mm2 == pytest.approx(750e3 / (0.75 * 420), rel=1e-9)
    assert r.reacciones_kn["A"] == pytest.approx((0.0, 500.0), abs=1e-9) and r.reacciones_kn["B"][1] == pytest.approx(500.0)
    assert r.tipo_nodo == {"A": "CCT", "B": "CCT", "C": "CCC"}


def test_resistencias_a_mano():
    r = verificar(caso().modelo)
    s, c = math.sin(TH), math.cos(TH)
    apoyo = [v for v in _v(r, "Puntal A-C") if v.nombre.endswith("extremo A")][0]
    carga = [v for v in _v(r, "Puntal A-C") if v.nombre.endswith("extremo C")][0]
    assert apoyo.capacidad == pytest.approx(0.75 * 0.85 * 0.60 * 28 * (300 * s + 200 * c) * 400 / 1e3, rel=1e-9)
    assert carga.capacidad == pytest.approx(0.75 * 0.85 * 0.60 * 28 * (150 * s + 200 * c) * 400 / 1e3, rel=1e-9)
    assert _v(r, "apoyo A")[0].capacidad == pytest.approx(0.75 * 0.85 * 0.80 * 28 * 300 * 400 / 1e3)
    assert _v(r, "carga C")[0].capacidad == pytest.approx(0.75 * 0.85 * 1.0 * 28 * 300 * 400 / 1e3)
    assert all(v.cumple for v in r.verificaciones) and r.cumple_lo_verificado
    assert _v(r, "Ángulo")[0].capacidad == pytest.approx(math.degrees(TH))
    assert any("C-A.4.3" in x for x in r.pendientes)        # el anclaje nunca se da por verificado


def test_puntal_insuficiente_no_cumple():
    r = verificar(caso(pu_kn=1600).modelo)                  # C = 1 442 kN > φFns bajo la carga (1 069 kN)
    assert r.estado == "VERIFICADO" and not r.cumple_lo_verificado
    assert not [v for v in _v(r, "Puntal A-C") if v.nombre.endswith("extremo C")][0].cumple


def test_tensor_con_area_declarada():
    r = verificar(caso(area_tensor_mm2=6 * 510.0).modelo)  # 6 barras #8: φ·As·fy = 0,75·3 060·420 = 963,9 kN ≥ 750
    t = _v(r, "Tensor A-B")[0]
    assert t.capacidad == pytest.approx(0.75 * 3060 * 420 / 1e3) and t.cumple
    r2 = verificar(caso(area_tensor_mm2=4 * 510.0).modelo)  # 642,6 kN < 750
    assert not _v(r2, "Tensor A-B")[0].cumple and not r2.cumple_lo_verificado


def test_botella_con_refuerzo_usa_075_y_lo_deja_pendiente():
    r = verificar(caso(tipo_puntal="botella_con_refuerzo").modelo)
    carga = [v for v in _v(r, "Puntal A-C") if v.nombre.endswith("extremo C")][0]
    s, c = math.sin(TH), math.cos(TH)
    assert carga.capacidad == pytest.approx(0.75 * 0.85 * 0.75 * 28 * (150 * s + 200 * c) * 400 / 1e3, rel=1e-9)
    apoyo = [v for v in _v(r, "Puntal A-C") if v.nombre.endswith("extremo A")][0]
    # en el apoyo gobierna el nodo CCT (0,80 > 0,75 → gobierna 0,75); igual al βs
    assert apoyo.capacidad == pytest.approx(0.75 * 0.85 * 0.75 * 28 * (300 * s + 200 * c) * 400 / 1e3, rel=1e-9)
    assert any("C-A.3.3" in x for x in r.pendientes)


def test_angulo_menor_de_25_es_abstencion():
    r = verificar(caso(luz_m=6.0, h_mm=900).modelo)       # z = 0,70 m, tanθ = 0,7/3 → θ = 13,1°
    assert r.estado == "ABSTENCION" and not r.cumple_lo_verificado and "C-A.2.5" in r.motivo_abstencion


def test_viga_que_no_es_de_gran_altura_lo_advierte():
    assert any("C.10.7.1" in a for a in caso(luz_m=6.0, h_mm=900).advertencias)
    assert not any("C.10.7.1" in a for a in caso().advertencias)


def test_cercha_inestable_es_abstencion():
    nodos = {"A": (0, 0), "B": (2, 0), "C": (1, 1), "D": (3, 1)}
    barras = (Barra("A", "C", "puntal", 200, 200), Barra("B", "C", "puntal", 200, 200), Barra("A", "B", "tensor"),
              Barra("C", "D", "puntal", 200, 200))
    m = ModeloPuntalTensor(nodos, barras, {"C": (0, -100)}, {"A": Apoyo("fijo", 200), "B": Apoyo("rodillo", 200)}, 300, 28)
    r = verificar(m)
    assert r.estado == "ABSTENCION" and "isostática" in r.motivo_abstencion


def test_puntal_que_sale_en_traccion_es_abstencion():
    """Si se declaran al revés (el tensor como puntal), la cercha no transfiere la carga como se supuso."""
    nodos = {"A": (0, 0), "B": (2, 0), "C": (1, 1)}
    barras = (Barra("A", "C", "puntal", 200, 200), Barra("B", "C", "puntal", 200, 200), Barra("A", "B", "puntal", 200, 200))
    m = ModeloPuntalTensor(nodos, barras, {"C": (0, -100)}, {"A": Apoyo("fijo", 200), "B": Apoyo("rodillo", 200)}, 300, 28)
    r = verificar(m)
    assert r.estado == "ABSTENCION" and "tracción" in r.motivo_abstencion


def test_equilibrio_con_carga_horizontal():
    """Ménsula idealizada: una carga con componente horizontal; las reacciones deben equilibrarla (C-A.2.2)."""
    p = caso()
    m = ModeloPuntalTensor(p.modelo.nodos, p.modelo.barras, {"C": (50.0, -1000.0)}, p.modelo.apoyos, 400, 28)
    r = verificar(m)
    assert r.estado == "VERIFICADO"
    assert sum(x for x, _ in r.reacciones_kn.values()) == pytest.approx(-50.0)
    assert sum(z for _, z in r.reacciones_kn.values()) == pytest.approx(1000.0)


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        caso(h_mm=150)
    with pytest.raises(ValueError):
        ModeloPuntalTensor({"A": (0, 0)}, (Barra("A", "X", "tensor"),), {}, {}, 300, 28)
