"""Contrato uniforme de motor-incendios (#357): hidráulica de la red de rociadores.

Las cifras se comparan contra test_hidraulica.py (Hazen-Williams escrito aparte) y contra el cálculo directo. Datos
ILUSTRATIVOS, no normativos: K = 80, P_min = 50 kPa, C = 120, d = 26,6 mm, codo 0,6 m, te lateral 1,5 m."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudHidraulica, hidraulica_red

T25 = dict(dn="1in", d_int_m=0.0266, c_hw=120.0)
LE = [dict(tipo="codo90", dn="1in", largo_m=0.6), dict(tipo="te_lateral", dn="1in", largo_m=1.5)]


def _sol(tramos, operan, **kw):
    base = dict(tramos=[dict(a=a, b=b, tuberia=T25) for a, b in tramos], alimentacion=(0.0, 0.0, 0.0),
                operan=operan, k_lpm_bar05=80.0, p_min_kpa=50.0, q_min_lpm=0.0, q_mangueras_lpm=0.0,
                fuente_demanda="ilustrativo (prueba)", longitudes_equivalentes=LE)
    base.update(kw)
    return SolicitudHidraulica(**base)


def test_un_rociador_coincide_con_hazen_williams():
    r = hidraulica_red(_sol([((0.0, 0.0, 0.0), (10.0, 0.0, 0.0))], [(10.0, 0.0, 0.0)]))
    assert r["presion_alimentacion"].valor["p_kpa"] == pytest.approx(67.31, abs=0.01)   # test_hidraulica: 67,3071
    assert r["caudal_alimentacion"].valor["q_total_lpm"] == pytest.approx(80 * math.sqrt(0.5), abs=0.01)
    assert r["velocidad_maxima"].valor == pytest.approx(1.697, abs=1e-3)
    assert r["presion_alimentacion"].unidad_si == "kPa"
    assert r["presion_alimentacion"].aviso_responsabilidad_profesional
    assert not r["presion_alimentacion"].en_borde_dominio

    nodo = (10.0, 0.0, 0.0)
    with pytest.raises(ValidationError, match="puntos de rociador duplicados"):
        _sol([((0.0, 0.0, 0.0), nodo)], [nodo, nodo])


def test_subida_suma_presion_estatica_y_mangueras():
    tr = [((0.0, 0.0, 0.0), (0.0, 0.0, 3.0)), ((0.0, 0.0, 3.0), (10.0, 0.0, 3.0))]
    r = hidraulica_red(_sol(tr, [(10.0, 0.0, 3.0)], q_mangueras_lpm=100.0))
    assert r["presion_alimentacion"].valor["p_kpa"] == pytest.approx(102.97, abs=0.01)  # test_hidraulica: 102,9676
    c = r["caudal_alimentacion"].valor
    assert c["q_total_lpm"] == pytest.approx(c["q_rociadores_lpm"] + 100.0, abs=0.01)


def test_velocidad_excedida_es_advertencia_y_borde():
    r = hidraulica_red(_sol([((0.0, 0.0, 0.0), (10.0, 0.0, 0.0))], [(10.0, 0.0, 0.0)], v_max_m_s=1.5))
    assert r["velocidad_maxima"].en_borde_dominio
    assert any("velocidad" in a for a in r["velocidad_maxima"].advertencias)


def test_sin_velocidad_maxima_lo_dice():
    r = hidraulica_red(_sol([((0.0, 0.0, 0.0), (10.0, 0.0, 0.0))], [(10.0, 0.0, 0.0)]))
    assert any("No se declaró" in a for a in r["velocidad_maxima"].advertencias)


def test_falta_longitud_equivalente_no_se_asume():
    tr = [((0.0, 0.0, 0.0), (0.0, 0.0, 3.0)), ((0.0, 0.0, 3.0), (10.0, 0.0, 3.0))]
    with pytest.raises(ValueError, match="longitud equivalente"):
        hidraulica_red(_sol(tr, [(10.0, 0.0, 3.0)], longitudes_equivalentes=[]))


@pytest.mark.parametrize("kw", [dict(k_lpm_bar05=0.0), dict(fuente_demanda=""), dict(q_min_lpm=-1.0),
                                dict(longitudes_equivalentes=LE + LE[:1]), dict(p_min_kpa=float("nan"))])
def test_entradas_invalidas(kw):
    with pytest.raises(ValidationError):
        _sol([((0.0, 0.0, 0.0), (10.0, 0.0, 0.0))], [(10.0, 0.0, 0.0)], **kw)
