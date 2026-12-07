"""#547 F3: pantalla con varios niveles de apoyo. Criterios X1–X4 preregistrados en el comentario F3 de #547."""
import dataclasses
import math

import numpy as np
import pytest

from src.pantalla_multinivel import (Envolvente, anclaje, cargas_apoyos, envolvente_arcilla_blanda,
                                     envolvente_arcilla_firme, envolvente_arena, etapas)
from src.tablestaca import GAMMA_AGUA, CasoPantalla, Estrato, dimensionar_un_apoyo, dimensionar_voladizo

ARENA = (Estrato(30.0, 18.0, 0.0, 30.0, 20.0),)


def test_x1_arena_homogenea_seca():
    e = envolvente_arena(CasoPantalla(ARENA, 8.0))
    assert e.p_max_kpa == pytest.approx(0.65 * (1 / 3) * 18.0 * 8.0, rel=1e-9)
    assert e.fuerza_kn_por_m == pytest.approx(0.65 * (1 / 3) * 18.0 * 8.0 ** 2, rel=1e-9)


def test_x1_arena_con_agua_y_sobrecarga():
    h, nf, q = 8.0, 2.0, 10.0
    e = envolvente_arena(CasoPantalla(ARENA, h, q, nf, h))
    sv = lambda z: 18.0 * np.minimum(z, nf) + (20.0 - GAMMA_AGUA) * np.maximum(z - nf, 0.0)
    pa = (1 / 3) * (18.0 * nf ** 2 / 2 + 18.0 * nf * (h - nf) + (20.0 - GAMMA_AGUA) * (h - nf) ** 2 / 2)
    esperado = 1.3 * pa + (1 / 3) * q * h + GAMMA_AGUA * (h - nf) ** 2 / 2
    assert e.fuerza_kn_por_m == pytest.approx(esperado, rel=1e-9)


@pytest.mark.parametrize("h,g,su,q", [(8.0, 17.0, 20.0, 10.0), (6.0, 18.0, 40.0, 0.0)])
def test_x1_arcilla_blanda(h, g, su, q):
    e = envolvente_arcilla_blanda(h, g, su, q)
    pm = max(g * h + q - 4 * su, 0.3 * g * h)
    assert e.p_max_kpa == pytest.approx(pm, rel=1e-12)
    assert e.fuerza_kn_por_m == pytest.approx(pm * (0.75 * h + 0.125 * h), rel=1e-9)


def test_x1_arcilla_firme_y_piso_del_agua():
    h, g, c = 10.0, 19.0, 0.3
    e = envolvente_arcilla_firme(h, g, c)
    assert e.fuerza_kn_por_m == pytest.approx(c * g * h * (0.5 * h + 0.25 * h), rel=1e-9)
    w = envolvente_arcilla_firme(h, g, 0.2, nf_m=0.0)
    assert np.all(w.p_kpa >= GAMMA_AGUA * w.z - 1e-9)              # nunca menos que el agua (H.5.1.2)


def test_x2_tres_puntales_a_mano():
    h, p0 = 9.0, 30.0
    z = np.linspace(0.0, h, 9001)
    env = Envolvente("uniforme", h, z, np.full_like(z, p0), p0, p0 * h)
    r = cargas_apoyos(env, (1.0, 4.0, 7.0))
    assert r.reacciones_kn_por_m == pytest.approx((2.5 * p0, 3.0 * p0, 2.5 * p0), rel=1e-9)
    assert r.reaccion_fondo_kn_por_m == pytest.approx(p0, rel=1e-9)
    assert r.momento_max_knm_por_m == pytest.approx(p0 * 3.0 ** 2 / 8, rel=1e-6)
    assert abs(r.residuo_kn_por_m) < 1e-9


def test_x2_equilibrio_con_envolvente_real():
    env = envolvente_arcilla_blanda(9.0, 17.0, 25.0, 10.0, nf_m=1.0)
    r = cargas_apoyos(env, (1.2, 3.7, 6.1))
    assert abs(r.residuo_kn_por_m) < 1e-9


def test_x3_etapas_identicas_a_f1():
    caso = CasoPantalla(ARENA, 9.0, 10.0, 2.0, 9.0)
    sec = etapas(caso, (1.0, 4.0, 7.0), 0.5, 1.5, factorizar="kp", factor_longitud=1.2)
    assert [e.profundidad_m for e in sec.etapas] == [1.5, 4.5, 7.5, 9.0]
    assert sec.etapas[0].resultado == dimensionar_voladizo(dataclasses.replace(caso, altura_m=1.5), 1.5, factorizar="kp", factor_longitud=1.2)
    for e, a in zip(sec.etapas[1:], (1.0, 4.0, 7.0)):
        assert e.apoyo_m == a
        assert e.resultado == dimensionar_un_apoyo(dataclasses.replace(caso, altura_m=e.profundidad_m), a, 1.5,
                                                   factorizar="kp", factor_longitud=1.2)
    assert sec.etapa_momento in (1, 2, 3, 4) and sec.etapa_hincado in (1, 2, 3, 4)


def test_x4_anclaje_a_mano():
    kw = dict(aps_mm2=420.0, fpu_mpa=1860.0, fraccion_tensor=0.6, d_tendon_mm=40.0, tau_tendon_lechada_kpa=2000.0,
              d_perforacion_mm=150.0, tau_lechada_terreno_kpa=150.0, fs_bulbo=2.0, bulbo_m=8.0)
    a = anclaje(180.0, 2.5, 15.0, **kw)
    t = 180.0 * 2.5 / math.cos(math.radians(15.0))
    caps = {"tensor": 0.6 * 1860 * 420 / 1e3, "tensor_lechada": 2000 * math.pi * 0.04 * 8.0,
            "lechada_terreno": 150 * math.pi * 0.15 * 8.0 / 2.0}
    assert a.carga_kn == pytest.approx(t, rel=1e-12)
    assert a.capacidad_tensor_kn == pytest.approx(caps["tensor"], rel=1e-12)
    assert a.capacidad_tensor_lechada_kn == pytest.approx(caps["tensor_lechada"], rel=1e-12)
    assert a.capacidad_lechada_terreno_kn == pytest.approx(caps["lechada_terreno"], rel=1e-12)
    assert a.modo_gobierna == min(caps, key=caps.get) == "lechada_terreno"
    assert a.cumple == (min(caps.values()) >= t)
    assert a.bulbo_requerido_m == pytest.approx(max(t / (2000 * math.pi * 0.04), t / (150 * math.pi * 0.15 / 2)), rel=1e-12)
    assert len(a.advertencias) == 2
