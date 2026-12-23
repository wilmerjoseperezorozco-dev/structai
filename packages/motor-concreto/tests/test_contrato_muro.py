"""Muro de contención por la API: contra cálculo a mano, y las unidades de la zapata que se corrigieron en el mismo cambio."""
import math
import os
import sys

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.contrato_api import SolicitudZapata, disenar_zapata_contrato  # noqa: E402
from src.contrato_muro import SolicitudMuro, muro_contrato  # noqa: E402

BASE = dict(altura_pantalla_m=3.0, gamma_relleno_kn_m3=18.0, phi_relleno_deg=30.0, sobrecarga_kpa=10.0, phi_apoyo_deg=28.0,
            q_adm_kpa=150.0, a_max_g=None, fc_mpa=28.0, fy_mpa=420.0)


def _muro(**kw):
    return muro_contrato(SolicitudMuro(**{**BASE, **kw}))


def _v(r, nombre, condicion="estatica"):
    return next(v for v in r.valor.verificaciones if v.nombre == nombre and v.condicion == condicion)


def test_estabilidad_a_mano():
    """Cuerpo rígido con las dimensiones que devuelve: Ka = 1/3, plano virtual en el talón, γc de B.3.2. La cuña entre la
    cara inclinada y la vertical de la corona es relleno."""
    from src.muro_contencion import GAMMA_CONCRETO_KN_M3 as gc
    r = _muro()
    g, b = r.valor.geometria, r.valor.geometria.ancho_base_m
    h, hz, tc, tb, p = g.altura_pantalla_m, g.espesor_zapata_m, g.espesor_corona_m, g.espesor_base_m, g.puntera_m
    ht = h + hz
    ph_s, ph_q = 0.5 * 18 / 3 * ht ** 2, 10 / 3 * ht
    cuna = 0.5 * (tb - tc) * h
    piezas = [(gc * b * hz, b / 2), (gc * tc * h, p + tc / 2), (gc * cuna, p + tc + (tb - tc) / 3),
              (18 * cuna, p + tc + 2 * (tb - tc) / 3), (18 * g.talon_m * h, b - g.talon_m / 2)]
    v, m = sum(f for f, _ in piezas), sum(f * x for f, x in piezas)
    vuelco = ph_s * ht / 3 + ph_q * ht / 2
    assert r.valor.ka == pytest.approx(1 / 3)
    assert r.valor.empuje_kn_m == pytest.approx(ph_s + ph_q)
    assert _v(r, "Volcamiento").valor == pytest.approx(m / vuelco, rel=1e-3)
    assert _v(r, "Deslizamiento").valor == pytest.approx(v * math.tan(math.radians(2 * 28 / 3)) / (ph_s + ph_q), rel=1e-3)
    q = 10 * (b - p - tc)
    e = b / 2 - (m + q * (p + tc + (b - p - tc) / 2) - vuelco) / (v + q)
    assert _v(r, "Presión máxima en el suelo").valor == pytest.approx((v + q) / b * (1 + 6 * abs(e) / b), rel=1e-3)


@pytest.mark.parametrize("tipologia", ["estandar", "dentellon"])
@pytest.mark.parametrize("a_max", [None, 0.15])
def test_todo_lo_que_se_devuelve_cumple(tipologia, a_max):
    r = _muro(tipologia=tipologia, a_max_g=a_max)
    v = r.valor
    assert v.cumple and all(x.cumple for x in v.verificaciones) and all(x.cumple for x in v.refuerzo)
    assert v.sismo_revisado is (a_max is not None) and len(v.verificaciones) == (4 if a_max is None else 8)
    assert (v.geometria.dentellon_profundidad_m > 0) is (tipologia == "dentellon")
    assert {x.elemento for x in v.refuerzo} == {"pantalla", "puntera", "talon"} | ({"dentellon"} if tipologia == "dentellon" else set())
    assert any("Sismo NO revisado" in a for a in r.advertencias) is (a_max is None)
    for x in v.refuerzo:
        assert x.as_provisto_mm2_m >= max(x.as_requerido_mm2_m, x.as_minimo_mm2_m) * 0.999


def test_desnivel_y_contorno():
    g = _muro().valor.geometria
    assert g.desnivel_m == pytest.approx(g.altura_pantalla_m + g.espesor_zapata_m - 1.0)
    xs, ys = zip(*g.contorno)
    assert max(xs) == pytest.approx(g.ancho_base_m) and max(ys) == pytest.approx(g.altura_pantalla_m + g.espesor_zapata_m)
    area = abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(g.contorno, g.contorno[1:] + g.contorno[:1]))) / 2
    assert area == pytest.approx(_muro().valor.cantidades.concreto_m3_m, rel=5e-3)


def test_sin_solucion_dice_por_que():
    with pytest.raises(ValueError, match="sigue sin cumplir: .*(deslizamiento|presión|volcamiento)"):
        _muro(altura_pantalla_m=8.0, q_adm_kpa=20.0)


def test_suelo_puramente_cohesivo_en_la_base():
    """φ = 0 y c > 0: el deslizamiento lo resiste solo la adherencia, FS = c·B/ΣH."""
    r = _muro(phi_apoyo_deg=0.0, c_apoyo_kpa=40.0)
    assert _v(r, "Deslizamiento").valor == pytest.approx(40 * r.valor.geometria.ancho_base_m / r.valor.empuje_kn_m, rel=1e-3)


@pytest.mark.parametrize("kw", [{"beta_deg": 30.0}, {"altura_pantalla_m": 12.0}, {"q_adm_kpa": float("nan")}, {"altura": 3.0}])
def test_entradas_rechazadas(kw):
    with pytest.raises(ValidationError):
        SolicitudMuro(**{**BASE, **kw})


def test_a_max_es_obligatorio():
    with pytest.raises(ValidationError):
        SolicitudMuro(**{k: v for k, v in BASE.items() if k != "a_max_g"})


def _zapata(**kw):
    return disenar_zapata_contrato(SolicitudZapata(**{**dict(
        c1_mm=400, c2_mm=400, P_serv=800.0, P_u=1100.0, q_adm_kpa=200.0, profundidad_desplante_m=1.5, peso_unitario_relleno_kn_m3=17.0,
        asentamiento_max_mm=25.0, ks_kn_m3=8000.0, fc_mpa=21.0, fy_mpa=420.0), **kw}))


def test_zapata_lados_en_metros():
    v = _zapata().valor
    assert v["Lx_m"] == pytest.approx(2.2) and v["Ly_m"] == pytest.approx(2.2)
    assert v["Lx_m"] * v["Ly_m"] * v["h_mm"] / 1000 == pytest.approx(v["volumen_concreto_m3"])


def test_zapata_utilizacion_solo_de_topes():
    """Una zapata que cumple no puede informar utilización > 1: antes daba 2,3 por el cociente d/d_mín."""
    r = _zapata()
    topes = [x for x in r.valor["verificaciones"] if x["sentido"] == "maximo"]
    assert r.valor["cumple"] and r.valor["utilizacion_maxima"] <= 1.0
    assert r.valor["utilizacion_maxima"] == pytest.approx(max(x["demanda"] / x["capacidad"] for x in topes))
    for x in r.valor["verificaciones"]:
        assert x["cumple"] == (x["demanda"] <= x["capacidad"] if x["sentido"] == "maximo" else x["demanda"] >= x["capacidad"] * 0.9999)


def test_zapata_lejos_del_borde_no_lo_marca():
    """El borde comparaba milímetros con 6 m y salía siempre encendido."""
    assert _zapata(P_serv=100.0, P_u=140.0, q_adm_kpa=400.0).en_borde_dominio is False
