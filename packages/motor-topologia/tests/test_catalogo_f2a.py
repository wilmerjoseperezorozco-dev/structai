"""F2a de #1203: casos de catálogo puntal-tensor contra cálculo a mano (NSR-10 C-A, C.11.8, C.15.5.3, C.10.7.1).

1) Viga alta con carga repartida: L = 3,0 m, h = 1 200, b = 400, wu = 600 kN/m, apoyos 300, tensor y cordón 200 mm,
   f'c = 28. z = 1 200 − 100 − 100 = 1 000 mm.
   n = 2: P = 900 kN en x = 0,75 m → tanθ = 1/0,75, senθ = 0,8, cosθ = 0,6; C = 900/0,8 = 1 125 kN; H = T = 900·0,75 =
     675 kN (= wL²/8 / z = 600·9/8 / 1,0); As = 675 000/(0,75·420) = 2 142,9 mm².
     Puntal en el apoyo: ws = 300·0,8 + 200·0,6 = 360 mm; φFns = 0,75·0,85·0,60·28·360·400 = 1 542,2 kN.
     Cordón: φFns = 0,75·14,28·200·400 = 856,8 kN ≥ 675.
   n = 4: P = 450 kN en 0,375 y 1,125 m: H1 = 450·0,375 = 168,75; H2 = 450·1,125 = 506,25; ΣH = T = 675 kN (igual).
2) Ménsula: av = 300, h = 600, b = 400, Vu = 400, Nuc = 80 kN, placa 200, tensor 100 (d = 550), columna 400 con barras a
   60 mm del borde, nodo en la columna a = 150 mm. A = (0,30; 0,55), C = (−0,075; 0): tanθ = 0,55/0,375 → θ = 55,71°.
   C = Vu/senθ = 484,1 kN; T = Vu·0,375/0,55 + Nuc = 272,7 + 80 = 352,7 kN.
   C.11.8.3.2.1: Vn ≤ mín(0,2·28; 3,3 + 0,08·28; 11)·400·550 = 5,54·220 000 = 1 218,8 kN (advertencia).
3) Extremo rebajado: h = 900, nariz 450, b = 300, Vu = 300, Nuc = 60 kN, apoyo a 150 mm, rebaje 300, colgante a 75 mm
   (x_h = 0,375 m), tensores de 100 y cordón de 100 mm: z1 = 0,50, z2 = 0,85, z4 = 0,05 m.
   Nodo 1: tanθ = 0,35/0,225; T13 = Nuc + Vu·0,225/0,35 = 60 + 192,86 = 252,86 kN.
   Nodo 3 (puntales a 45° desde 2 y a α desde 4, tanα = 0,45/0,35): C43 = T13/(senα + cosα); C23 = C43·senα·√2.
   Nodo 2: colgante H = Vu + C43·senα = 442,2 kN; nodo 4: C45 = √2·Vu = 424,3 kN; T46 = C43·cosα + Vu = 410,6 kN.
4) Encepado de 2 pilotes: separación 1,8 m, h = 1 000, d = 400 (lado equivalente 354,5 mm), columna 400, Pu = 2 000,
   tensor 200 sobre un empotramiento de 100 mm, nodo superior 200: z0 = 0,20, z = 0,90 − 0,20 = 0,70 m, tanθ = 0,7/0,9.
   C = 1 000/senθ = 1 628,8 kN; T = 1 000·0,9/0,7 = 1 285,7 kN. C.15.5.3: 900 ≤ 2·(1 000 − 100) → se permite C-A.
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.puntal_tensor import (AbstencionCatalogo, PropuestaCatalogo, encepado_cuatro_pilotes,  # noqa: E402
                               encepado_dos_pilotes, extremo_rebajado, mensula_corta, verificar,
                               viga_alta_carga_distribuida)


def _f(r):
    return {(x.i, x.j): x.fuerza_kn for x in r.fuerzas}


def _v(r, texto):
    return [v for v in r.verificaciones if texto in v.nombre]


# ── 1) viga alta con carga repartida ─────────────────────────────────────────────────────────────────────────
def distribuida(**kw):
    base = dict(luz_m=3.0, h_mm=1200, b_mm=400, wu_kn_m=600, ancho_apoyo_mm=300, ancho_tensor_mm=200, fc_mpa=28)
    base.update(kw)
    return viga_alta_carga_distribuida(**base)


def test_distribuida_n2_a_mano():
    p = distribuida()
    assert p.theta_grados == pytest.approx(math.degrees(math.atan2(1.0, 0.75)))
    r = verificar(p.modelo)
    assert r.estado == "VERIFICADO" and r.cumple_lo_verificado
    f = _f(r)
    assert f[("A", "N1")] == pytest.approx(-1125.0) and f[("B", "N2")] == pytest.approx(-1125.0)
    assert f[("N1", "N2")] == pytest.approx(-675.0) and f[("A", "B")] == pytest.approx(675.0)
    assert f[("N1", "B")] == pytest.approx(0.0, abs=1e-6)               # diagonal estabilizadora, fuerza nula
    assert r.reacciones_kn["A"][1] == pytest.approx(900.0) and r.reacciones_kn["B"][1] == pytest.approx(900.0)
    apoyo = [v for v in _v(r, "Puntal A-N1") if v.nombre.endswith("extremo A")][0]
    assert apoyo.capacidad == pytest.approx(0.75 * 0.85 * 0.60 * 28 * 360 * 400 / 1e3)
    assert _v(r, "Puntal N1-N2")[0].capacidad == pytest.approx(0.75 * 0.85 * 0.60 * 28 * 200 * 400 / 1e3)
    t = [x for x in r.fuerzas if (x.i, x.j) == ("A", "B")][0]
    assert t.area_acero_requerida_mm2 == pytest.approx(675e3 / (0.75 * 420))
    # la barra nula no entra en el ángulo ni cambia el tipo de nodo (N1 sigue CCC, βn = 1,0)
    assert r.tipo_nodo["N1"] == "CCC" and not any("N1-B" in v.nombre for v in r.verificaciones)
    assert any("N1-B" in x and "fuerza nula" in x for x in r.pendientes)


def test_distribuida_n4_mismo_tensor_y_abanico():
    r = verificar(distribuida(n_cargas=4).modelo)
    assert r.estado == "VERIFICADO" and r.cumple_lo_verificado
    f = _f(r)
    assert f[("A", "B")] == pytest.approx(600 * 3.0 ** 2 / 8 / 1.0)      # wL²/8 / z = 675 kN, como con n = 2
    assert f[("N1", "N2")] == pytest.approx(-450 * 0.375) and f[("N2", "N3")] == pytest.approx(-675.0)
    assert f[("A", "N1")] == pytest.approx(-450 / math.sin(math.atan2(1.0, 0.375)))
    assert f[("A", "N2")] == pytest.approx(-450 / math.sin(math.atan2(1.0, 1.125)))


def test_distribuida_validaciones_y_advertencia():
    with pytest.raises(ValueError):
        distribuida(n_cargas=3)
    assert any("C.10.7.1" in a for a in distribuida(luz_m=6.0, h_mm=1000).advertencias)
    assert not any("C.10.7.1" in a for a in distribuida().advertencias)


# ── 2) ménsula corta ─────────────────────────────────────────────────────────────────────────────────────────
def mensula(**kw):
    base = dict(av_mm=300, h_mm=600, b_mm=400, vu_kn=400, nuc_kn=80, ancho_placa_mm=200, ancho_tensor_mm=100,
                ancho_columna_mm=400, eje_barras_columna_mm=60, ancho_nodo_columna_mm=150, fc_mpa=28)
    base.update(kw)
    return mensula_corta(**base)


def test_mensula_a_mano():
    p = mensula()
    th = math.atan2(0.55, 0.375)
    s, c = math.sin(th), math.cos(th)
    assert p.theta_grados == pytest.approx(math.degrees(th))
    r = verificar(p.modelo)
    assert r.estado == "VERIFICADO" and r.cumple_lo_verificado
    f = _f(r)
    assert f[("A", "C")] == pytest.approx(-400 / s) and f[("A", "B")] == pytest.approx(400 * 0.375 / 0.55 + 80)
    assert r.reacciones_kn["B"] == pytest.approx((-(400 * 0.375 / 0.55 + 80), 0.0), abs=1e-9)
    assert r.reacciones_kn["C"] == pytest.approx((400 * 0.375 / 0.55, 400.0))
    en_a = [v for v in _v(r, "Puntal A-C") if v.nombre.endswith("extremo A")][0]
    en_c = [v for v in _v(r, "Puntal A-C") if v.nombre.endswith("extremo C")][0]
    assert en_a.capacidad == pytest.approx(0.75 * 0.85 * 0.60 * 28 * (200 * s + 100 * c) * 400 / 1e3)
    assert en_c.capacidad == pytest.approx(0.75 * 0.85 * 0.60 * 28 * 150 * (s + c) * 400 / 1e3)
    placa = _v(r, "carga A")[0]
    assert placa.demanda == pytest.approx(math.hypot(400, 80))
    assert placa.capacidad == pytest.approx(0.75 * 0.85 * 0.80 * 28 * 200 * 400 / 1e3)
    # la unión con la columna no es cara de apoyo: no hay verificación C-A.5 en B ni C, y queda pendiente
    assert not _v(r, "apoyo") and sum("unión con la columna" in x for x in r.pendientes) == 2


def test_mensula_c118_solo_advierte():
    adv = mensula().advertencias
    assert any("C.11.8.3.2.1" in a and "1218.8" in a for a in adv)
    assert any("C.11.8.5" in a and f"{0.04 * 28 / 420 * 400 * 550:.0f}" in a for a in adv)
    assert any("C.11.8.6" in a for a in adv)
    assert any("Nuc" in a and "C.11.8.3.4" in a for a in mensula(nuc_kn=40).advertencias)
    assert not any("C.11.8.3.4" in a for a in adv)
    assert any("≥ 2" in a and "C.11.8.1" in a for a in mensula(av_mm=1200).advertencias)
    assert any("INCUMPLE" in a and "C.11.8.2" in a for a in mensula(altura_borde_exterior_mm=200).advertencias)
    # incumplir C.11.8 no cambia el resultado C-A: es advertencia
    r = verificar(mensula(altura_borde_exterior_mm=200).modelo)
    assert r.cumple_lo_verificado


def test_mensula_sin_nuc_y_con_puntal_insuficiente():
    r = verificar(mensula(nuc_kn=0).modelo)
    assert _f(r)[("A", "B")] == pytest.approx(400 * 0.375 / 0.55)
    r2 = verificar(mensula(vu_kn=900, nuc_kn=180).modelo)              # C = 1 089 kN > φFns en C (893 kN)
    assert r2.estado == "VERIFICADO" and not r2.cumple_lo_verificado


# ── 3) extremo rebajado ──────────────────────────────────────────────────────────────────────────────────────
def rebajado(**kw):
    base = dict(h_mm=900, h_nariz_mm=450, b_mm=300, vu_kn=300, nuc_kn=60, distancia_apoyo_mm=150,
                longitud_rebaje_mm=300, distancia_colgante_mm=75, ancho_apoyo_mm=150, ancho_tensor_nariz_mm=100,
                ancho_tensor_inferior_mm=100, profundidad_cordon_superior_mm=100, fc_mpa=28)
    base.update(kw)
    return extremo_rebajado(**base)


def test_extremo_rebajado_a_mano():
    r = verificar(rebajado().modelo)
    assert r.estado == "VERIFICADO"
    f = _f(r)
    al = math.atan2(0.45, 0.35)
    t13 = 60 + 300 * 0.225 / 0.35
    c43 = t13 / (math.sin(al) + math.cos(al))
    assert f[("1", "3")] == pytest.approx(t13)
    assert f[("1", "2")] == pytest.approx(-300 / math.sin(math.atan2(0.35, 0.225)))
    assert f[("4", "3")] == pytest.approx(-c43) and f[("2", "3")] == pytest.approx(-c43 * math.sin(al) * math.sqrt(2))
    assert f[("2", "4")] == pytest.approx(300 + c43 * math.sin(al))       # colgante = Vu + vertical del puntal 2-3
    assert f[("4", "5")] == pytest.approx(-300 * math.sqrt(2))
    assert f[("4", "6")] == pytest.approx(c43 * math.cos(al) + 300)
    assert f[("2", "5")] == pytest.approx(-(300 * 0.225 / 0.35 - c43 * math.sin(al)))
    # el corte hacia la región-B equilibra Vu y Nuc
    assert sum(z for _, z in r.reacciones_kn.values()) == pytest.approx(-300.0)
    assert sum(x for x, _ in r.reacciones_kn.values()) == pytest.approx(60.0)
    assert any("barras inclinadas" in a for a in rebajado().advertencias)


def test_extremo_rebajado_puntales_interiores_angostos_no_cumple():
    assert not verificar(rebajado().modelo).cumple_lo_verificado        # 100 mm: el puntal 4-5 (424 kN) no cabe
    r = verificar(rebajado(ancho_puntales_interiores_mm=250).modelo)
    assert r.estado == "VERIFICADO" and r.cumple_lo_verificado          # 0,75·14,28·250·300 = 803,3 kN ≥ 424
    assert _v(r, "Puntal 4-5")[0].capacidad == pytest.approx(0.75 * 0.85 * 0.60 * 28 * 250 * 300 / 1e3)


def test_extremo_rebajado_nariz_muy_alta_es_abstencion_por_angulo():
    # nariz casi del alto de la viga: el puntal 1-2 queda casi vertical y forma < 25° con el colgante (C-A.2.5)
    r = verificar(rebajado(h_nariz_mm=800, distancia_apoyo_mm=280, longitud_rebaje_mm=300, distancia_colgante_mm=20,
                           ancho_puntales_interiores_mm=250).modelo)
    assert r.estado == "ABSTENCION" and "C-A.2.5" in r.motivo_abstencion


# ── 4) encepados ─────────────────────────────────────────────────────────────────────────────────────────────
def encepado(**kw):
    base = dict(separacion_pilotes_m=1.8, h_mm=1000, ancho_encepado_mm=600, diametro_pilote_mm=400, pu_kn=2000,
                columna_plano_mm=400, columna_normal_mm=400, ancho_tensor_mm=200, empotramiento_pilote_mm=100, fc_mpa=28)
    base.update(kw)
    return encepado_dos_pilotes(**base)


def test_encepado_dos_pilotes_a_mano():
    p = encepado()
    assert isinstance(p, PropuestaCatalogo)
    th = math.atan2(0.7, 0.9)
    s, c = math.sin(th), math.cos(th)
    dq = 400 * math.sqrt(math.pi) / 2
    assert p.modelo.espesor_mm == pytest.approx(dq)                    # cara de apoyo = área del pilote
    r = verificar(p.modelo)
    f = _f(r)
    assert f[("A", "C")] == pytest.approx(-1000 / s) and f[("A", "B")] == pytest.approx(1000 * 0.9 / 0.7)
    assert _v(r, "apoyo A")[0].capacidad == pytest.approx(0.75 * 0.85 * 0.80 * 28 * math.pi * 400 ** 2 / 4 / 1e3)
    en_pilote = [v for v in _v(r, "Puntal A-C") if v.nombre.endswith("extremo A")][0]
    assert en_pilote.capacidad == pytest.approx(0.75 * 0.85 * 0.60 * 28 * (dq * s + 200 * c) * dq / 1e3)
    assert "βs = 0.60" in en_pilote.nota                                 # C.15.5.3 → C-A.3.2.2(b)
    assert not r.cumple_lo_verificado                                   # 1 629 kN > φFns: el ancho conservador gobierna
    r2 = verificar(encepado(pu_kn=1200).modelo)
    assert r2.cumple_lo_verificado


def test_encepado_c1553_abstencion():
    a = encepado(separacion_pilotes_m=4.0, h_mm=800)                     # 2 000 > 2·700
    assert isinstance(a, AbstencionCatalogo) and a.norma == "C.15.5.3"
    assert isinstance(encepado(separacion_pilotes_m=3.6, h_mm=1000), PropuestaCatalogo)   # 1 800 = 2·900, límite


def test_encepado_cuatro_pilotes_delega_en_3d():
    from src.puntal_tensor_3d import PropuestaCatalogo3D
    p = encepado_cuatro_pilotes(1.8, 1.8, 1000, 600, 1200, 500, 500, 200, 100, 28)
    assert isinstance(p, PropuestaCatalogo3D)
