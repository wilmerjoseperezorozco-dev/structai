"""#136: tiempos que la malla no resuelve y correlación con coeficientes de variación diminutos."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import math

import pytest

from src.contrato_api import SolicitudMulticapa, multicapa_contrato
from src.montecarlo import correlacion_fisica_inducida


def _u(t, nodos=40):
    return multicapa_contrato(SolicitudMulticapa(capas=[dict(espesor_m=1.0, cv_m2_dia=1.0, mv_kpa_inv=1e-3, delta_sigma_kpa=100.0)],
                                                 tiempos_dias=[t], drenaje_superior=True, drenaje_inferior=False, nodos_por_capa=nodos))


def test_tiempo_no_resuelto_se_avisa_y_el_resuelto_coincide_con_terzaghi():
    r = _u(1e-5)
    assert r.valor["grado"][0] < 0.3 * 2 * math.sqrt(1e-5 / math.pi)            # el error que antes pasaba callado
    assert r.en_borde_dominio and "malla" in r.advertencias[0]
    bien = _u(0.1)
    assert bien.valor["grado"][0] == pytest.approx(2 * math.sqrt(0.1 / math.pi), rel=5e-3)
    assert not bien.en_borde_dominio and not bien.advertencias


@pytest.mark.parametrize("cv", [1e-9, 1e-4])
def test_correlacion_con_cv_pequeno_tiende_a_la_latente(cv):
    assert correlacion_fisica_inducida(0.5, cv, cv) == pytest.approx(0.5, rel=1e-6)
