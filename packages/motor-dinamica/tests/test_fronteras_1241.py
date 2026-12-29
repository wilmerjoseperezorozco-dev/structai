"""Tiempos muy cortos y amortiguamiento casi crítico (#1241)."""
import math
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import un_gdl as g  # noqa: E402
from src.schemas import Sistema1GDL, SolicitudVibracionLibre  # noqa: E402


@pytest.mark.parametrize("xi", [0.0, 0.05, 0.7])
def test_escalon_y_rampa_en_tiempos_muy_cortos(xi):
    for t in (1e-9, 1e-6):
        assert g._escalon_unit(1.0, 1.0, xi, t) == pytest.approx(t * t / 2, rel=1e-5)
        assert g._rampa_unit(1.0, 1.0, xi, t) == pytest.approx(t**3 / 6, rel=1e-5)


@pytest.mark.parametrize("xi", [0.0, 0.05, 0.7])
def test_la_serie_empalma_con_la_formula_cerrada(xi):
    k, w = 5.0, 3.0
    for f in (g._escalon_unit, g._rampa_unit):
        a, b = f(k, w, xi, (g.X_SERIE - 1e-9) / w), f(k, w, xi, (g.X_SERIE + 1e-9) / w)
        assert a == pytest.approx(b, rel=1e-6)


def test_casi_critico_no_agota_el_equipo():
    t0 = time.perf_counter()
    r = g.vibracion_libre(SolicitudVibracionLibre(sistema=Sistema1GDL(masa_kg=1.0, rigidez_n_m=1.0, razon_amortiguamiento=math.nextafter(1.0, 0.0)),
                                                  desplazamiento_inicial_m=0.01, velocidad_inicial_m_s=0.0, duracion_s=5.0, puntos=5))
    assert time.perf_counter() - t0 < 5 and r.decremento_logaritmico_integrado is None
