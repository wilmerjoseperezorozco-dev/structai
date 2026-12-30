"""Tramos sin describir en el perfil compresible: no se puede afirmar que cumple (#136, #559)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from src.contrato_api import EstratoTotal, SolicitudAsentamientoTotal, asentamiento_total_contrato


def _r(z_medio=(3.0,), q=100.0, **kw):
    e = [EstratoTotal(espesor_m=2.0, z_medio_m=z, sigma0_kpa=60.0, sigma_p_kpa=60.0, cc=0.3, cr=0.05, e0=1.0, cv_m2_dia=0.05,
                      hdr_m=1.0, c_alfa=0.01) for z in z_medio]
    return asentamiento_total_contrato(SolicitudAsentamientoTotal(
        q_kpa=q, B_m=2.0, L_m=2.0, es_kpa=10000.0, nu=0.3, estratos=e, metodo="2a1", tipo_cimentacion="aislada", **kw))


def test_hueco_deja_el_cumplimiento_sin_evaluar_y_lo_dice():
    r = _r((3.0,))
    assert r.valor["cumple_asentamiento_total"] is None
    assert any("0–2 m" in a and "sin evaluar" in a for a in r.advertencias)


def test_perfil_continuo_o_hueco_declarado_si_se_evalua():
    assert _r((1.0, 3.0)).valor["cumple_asentamiento_total"] is True
    r = _r((3.0,), huecos_no_compresibles="Grava densa, sondeos 1 y 2")
    assert r.valor["cumple_asentamiento_total"] is True and any("sondeos 1 y 2" in x for x in r.supuestos)


def test_superar_el_limite_sigue_siendo_no_cumple():
    assert _r((3.0,), q=5000.0).valor["cumple_asentamiento_total"] is False
