"""La red de flujo contra una referencia sin malla, también con anchos distintos y en los extremos del dominio (#1325)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

import referencia_modal  # noqa: E402
from motor_suelos.red_flujo import SolicitudRedFlujo, exacta_simetrica, resolver_red_flujo  # noqa: E402

T, KV, DH = 10.0, 1e-5, 4.0


@pytest.mark.parametrize("d_T", [0.05, 0.5, 0.95])
@pytest.mark.parametrize("b, razon", [(0.5, 1), (1, 10), (6, 1)])
def test_la_referencia_coincide_con_la_transformacion_conforme(d_T, b, razon):
    exacta = exacta_simetrica(T, d_T * T, b * T, razon * KV, KV)
    r = referencia_modal.resolver(T, d_T * T, b * T, b * T, razon * KV, KV)
    assert (r.factor_forma, r.gradiente) == pytest.approx(exacta, rel=1e-7)


def test_la_referencia_no_depende_de_sus_propios_terminos_y_es_reciproca():
    caso = (T, 9.5, 5.0, 30.0, 1e-4, KV)
    base = referencia_modal.resolver(*caso)
    assert referencia_modal.resolver(*caso, bases=20, modos=60000) == pytest.approx(base, rel=1e-6)
    invertido = referencia_modal.resolver(T, 9.5, 30.0, 5.0, 1e-4, KV)
    assert invertido.factor_forma == pytest.approx(base.factor_forma, rel=1e-9)      # el caudal no depende del sentido


@pytest.mark.parametrize("d_T, b1, b2, razon", [
    (0.05, 1, 0.5, 0.2), (0.05, 0.5, 1, 10),          # hincado mínimo; el caudal más bajo y el margen de i más justo
    (0.15, 6, 1, 0.2), (0.15, 1, 6, 30),
    (0.3, 0.3, 6, 1), (0.5, 6, 0.5, 1), (0.7, 3, 6, 30),
    (0.85, 0.5, 6, 10), (0.95, 1, 6, 30),             # márgenes más justos del barrido
    (0.95, 0.5, 0.3, 1), (0.95, 0.3, 6, 1),           # corrección de malla más grande
])
def test_anchos_distintos_quedan_del_lado_seguro(d_T, b1, b2, razon):
    v = resolver_red_flujo(SolicitudRedFlujo(
        espesor_estrato_m=T, ancho_aguas_arriba_m=b1 * T, ancho_aguas_abajo_m=b2 * T, hincado_m=d_T * T,
        carga_aguas_arriba_m=DH, carga_aguas_abajo_m=0, permeabilidad_horizontal_m_s=razon * KV, permeabilidad_vertical_m_s=KV,
        peso_especifico_saturado_kn_m3=19, peso_especifico_agua_kn_m3=9.81))
    r = referencia_modal.resolver(T, d_T * T, b1 * T, b2 * T, razon * KV, KV)
    assert 1.0 <= v.gradiente_salida / (DH * r.gradiente) <= 1.05
    if b2 < d_T / 2:                                   # el prisma de d/2 no cabe en lo modelado (#1243)
        assert v.exceso_carga_medio_prisma_m is None and v.factor_seguridad_levantamiento is None
        assert any("levantamiento" in a for a in v.advertencias)
    else:
        assert 1.0 <= v.exceso_carga_medio_prisma_m / (DH * r.carga_prisma) <= 1.05
    assert v.factor_forma == pytest.approx(r.factor_forma, rel=0.015)
    ic = (19 - 9.81) / 9.81                            # los dos factores de seguridad heredan ese lado seguro
    assert 0.95 <= v.factor_seguridad_sifonamiento / (ic / (DH * r.gradiente)) <= 1.0
    if b2 >= d_T / 2:
        assert 0.95 <= v.factor_seguridad_levantamiento / (ic * d_T * T / (DH * r.carga_prisma)) <= 1.0
