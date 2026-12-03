"""Contrato uniforme de motor-estructural (#357): mismos números que la respuesta de siempre, y advertencias que dicen
por qué el chequeo del nudo es indicativo (NSR-10 C.21.7.2.1, C.21.7.4.1 y C.9.3.4(c), cotejados con el texto oficial)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import numpy as np
import pytest

from src.contrato_api import resultados_estribos, resultados_nudo
from src.load_engine import CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, calcular_demanda_cortante_nudo, \
    chequeo_nsr10_nudo
from src.models import AnalisisNudoResponse, InspeccionEstribosResponse
from src.vision_engine import InfracortexVisionSensor

PROPS = {"fc": 28.0, "fy": 420.0, "b": 300.0, "h": 300.0, "d": 265.0, "Av": 56.5, "s": 75.0}


def _nudo(Vu_N=None, xi_pct=5.0):
    demanda = calcular_demanda_cortante_nudo(CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0,
                                             xi_pct=xi_pct)
    chequeo = chequeo_nsr10_nudo(PROPS, demanda["Vu_diseno_N"] if Vu_N is None else Vu_N)
    return demanda, chequeo, resultados_nudo(demanda, chequeo, PROPS, num_pisos=3)


def test_nudo_reporta_los_mismos_numeros_que_la_respuesta():
    demanda, chequeo, r = _nudo()
    assert set(r) == {"aceleracion_espectral", "demanda_cortante", "verificacion_cortante_nudo"}
    assert r["aceleracion_espectral"].valor["Sa_g"] == pytest.approx(0.45, abs=1e-3)
    assert r["demanda_cortante"].valor["Vu_kN"] == pytest.approx(47.20, abs=0.01)
    v = r["verificacion_cortante_nudo"].valor
    assert v["phi_Vn_kN"] == chequeo["phi_Vn_kN"] == pytest.approx(116.52, abs=0.01)
    assert v["margen_pct"] == pytest.approx(59.5, abs=0.1)
    assert v["cumple_indicativo"] is True
    assert r["verificacion_cortante_nudo"].en_borde_dominio is False


def test_nudo_advierte_que_no_es_la_verificacion_de_C217():
    _, _, r = _nudo()
    adv = " ".join(r["verificacion_cortante_nudo"].advertencias)
    assert "C.21.7.2.1" in adv and "C.9.3.4(c)" in adv and "0.85" in adv
    assert "cuatro caras" in adv
    assert "firma el ingeniero" in adv
    assert any("Atlántico" in a for a in r["demanda_cortante"].advertencias)


def test_nudo_en_falla_y_en_borde():
    _, _, r = _nudo(Vu_N=200_000.0)
    assert r["verificacion_cortante_nudo"].valor["cumple_indicativo"] is False
    _, chequeo, r = _nudo(Vu_N=0.95 * 116_520.0)  # margen ≈ 5 %
    assert abs(chequeo["margen_pct"]) <= 10
    assert r["verificacion_cortante_nudo"].en_borde_dominio is True


def test_nudo_amortiguamiento_distinto_de_5_queda_como_supuesto():
    _, _, r = _nudo(xi_pct=15.0)
    assert any("ξ = 15 %" in s for s in r["aceleracion_espectral"].supuestos)
    assert any("estudio de aislamiento" in a for a in r["aceleracion_espectral"].advertencias)


def test_estribos_resume_las_separaciones():
    sensor = InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0)
    _, seps = sensor.analizar(np.full((500, 600, 3), 45, dtype=np.uint8), [60, 130, 200, 280, 390, 460])
    c = resultados_estribos(seps, 75.0, 1.0)["separacion_estribos"]
    assert c.valor == {"separacion_max_mm": 110.0, "s_max_diseno_mm": 75.0, "pares_medidos": 5, "fallos": 2,
                       "cumple": False}
    assert c.en_borde_dominio is False
    assert any("límite normativo" in a for a in c.advertencias)


def test_estribos_en_borde_y_cumple():
    sensor = InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0)
    _, seps = sensor.analizar(np.full((300, 300, 3), 45, dtype=np.uint8), [10, 80, 150])
    c = resultados_estribos(seps, 75.0, 1.0)["separacion_estribos"]
    assert c.valor["cumple"] is True and c.valor["separacion_max_mm"] == 70.0
    assert c.en_borde_dominio is True  # 70/75 = 0.93


def test_los_modelos_de_respuesta_aceptan_el_contrato_y_lo_dejan_opcional():
    _, _, r = _nudo()
    campos = AnalisisNudoResponse.model_fields
    assert "resultados" in campos and campos["resultados"].default is None
    assert InspeccionEstribosResponse.model_fields["resultados_contrato"].default is None
    from src.models import ResultadoMotor
    assert all(isinstance(x, ResultadoMotor) for x in r.values())
