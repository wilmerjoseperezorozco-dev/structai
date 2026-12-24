import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import muro_contencion as m
from src.contrato_extras import SolicitudFiguras, figuras_contrato
from src.excavacion_estabilidad import SueloExc


@pytest.mark.parametrize("eta, valido", [(0.0, True), (1.0, True), (1.5, False), (-0.5, False), (float("nan"), False)])
def test_eta_pasivo_es_una_fraccion_903(eta, valido):
    g, r = m.GeometriaMuro(3.0, 0.5, 0.3, 0.3, 0.6, 2.6), m.Relleno(18, 30)
    s = m.SueloApoyo(phi_deg=30, q_adm_kpa=200, c_kpa=10, eta_pasivo_dentellon=eta)
    if valido:
        assert m.verificar_estabilidad(g, r, s).cumple
    else:
        with pytest.raises(ValueError, match="eta_pasivo_dentellon"):
            m.verificar_estabilidad(g, r, s)


def test_figuras_sin_detalles_no_dice_que_cumple_815():
    r = figuras_contrato(SolicitudFiguras(barra="5", fc_mpa=21, fy_mpa=420))
    assert r.valor.cumple_todo is None and any("no se verificó" in a for a in r.advertencias)
    r = figuras_contrato(SolicitudFiguras(barra="5", fc_mpa=21, fy_mpa=420, doblado={"diametro_mm": 500}))
    assert r.valor.cumple_todo is True


@pytest.mark.parametrize("sat", [5.0, 9.81, 17.0])
def test_peso_saturado_fisico_679(sat):
    SueloExc(18, 5, 30, 20)
    with pytest.raises(ValueError, match="gamma_sat"):
        SueloExc(18, 5, 30, sat)
