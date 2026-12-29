"""Límite de sección controlada por compresión con εy = fy/Es, NSR-10 C.10.3.3 (#457).

Criterios preregistrados en el issue #457 antes de implementar. El 1 (fy = 420 idéntico a master) y el 3 (cambio de
φMn en 200 secciones × 25 Pu) se midieron contra master y se reportan en el issue; aquí quedan las pruebas directas.
Que la curva use εy lo prueba test_curva_exacta.py: su referencia escribe C.10.3.3 aparte e incluye fy = 280 y 520.
El caso A de StructurePoint (fy = 413,7 MPa) queda en test_validacion_structurepoint.py.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src.columna import EPS_COMPRESION, ES, eps_compresion, phi_de_eps_t


def test_grado_420_conserva_0002():
    """C.10.3.3 permite fijar 0,002 para Grado 420: ningún resultado de 420 cambia."""
    assert eps_compresion(420) == EPS_COMPRESION == 0.002
    assert eps_compresion(420.0) == 0.002


@pytest.mark.parametrize("fy", [280.0, 520.0])
def test_phi_065_hasta_eps_y_y_lineal_hasta_0005(fy):
    """Criterio 2: φ = 0,65 hasta εt = εy = fy/Es y lineal hasta 0,90 en εt = 0,005."""
    ey = fy / ES
    assert eps_compresion(fy) == pytest.approx(ey)
    assert float(phi_de_eps_t(0.0, fy)) == 0.65
    assert float(phi_de_eps_t(ey, fy)) == pytest.approx(0.65)
    assert float(phi_de_eps_t(ey - 1e-6, fy)) == 0.65
    assert float(phi_de_eps_t(0.005, fy)) == pytest.approx(0.90)
    assert float(phi_de_eps_t(0.010, fy)) == 0.90
    for t in (0.25, 0.5, 0.75):
        e = ey + t * (0.005 - ey)
        assert float(phi_de_eps_t(e, fy)) == pytest.approx(0.65 + 0.25 * t)


def test_phi_arreglo_igual_a_escalar():
    et = np.linspace(-0.001, 0.008, 50)
    v = phi_de_eps_t(et, 520.0)
    assert all(v[i] == pytest.approx(float(phi_de_eps_t(e, 520.0))) for i, e in enumerate(et))
