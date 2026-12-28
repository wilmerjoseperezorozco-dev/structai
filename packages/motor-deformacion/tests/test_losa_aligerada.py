"""Auditoría de losas: la clase «placa_aligerada» se analizaba como losa maciza."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.clasificador import elemento_desde_deteccion
from src.geometry import seccion_aligerada, seccion_rectangular


def test_inercia_de_la_t_a_mano():
    # Por nervio: ala 600×50 y alma 100×150; y = 58,33 mm desde arriba; I = 1,34375e8 mm⁴ cada 0,6 m
    y = (600 * 50 * 25 + 100 * 150 * 125) / (600 * 50 + 100 * 150)
    i = 600 * 50 ** 3 / 12 + 30000 * (y - 25) ** 2 + 100 * 150 ** 3 / 12 + 15000 * (125 - y) ** 2
    assert seccion_aligerada(1.0, 0.20).Ix == pytest.approx(i / 0.6 * 1e-12, rel=1e-9)


def test_la_deteccion_no_usa_la_seccion_maciza():
    e = elemento_desde_deteccion("placa_aligerada")
    assert seccion_rectangular(1.0, 0.20).Ix / e.seccion.Ix == pytest.approx(2.977, abs=0.01)


def test_altura_imposible():
    with pytest.raises(ValueError):
        seccion_aligerada(1.0, 0.08)
