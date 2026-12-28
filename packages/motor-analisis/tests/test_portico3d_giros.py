"""La rotación y la rigidez de cada barra se calculan una vez; el resultado debe ser el mismo que recalculándolas."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src.portico3d import Caso3D, Elemento3D, Nodo3D, Portico3D  # noqa: E402

B = dict(E=2e7, G=8e6, A=0.1, Iy=1e-3, Iz=2e-3, J=1e-3)
NODOS = [Nodo3D(0, 0, 0), Nodo3D(0, 0, 3), Nodo3D(4, 1, 3.5)]


def _modelo(eje=None):
    return Portico3D(NODOS, [Elemento3D(0, 1, **B), Elemento3D(1, 2, **B, eje_ref=eje)], {0: (True,) * 6})


def test_igual_que_recalcular():
    m = _modelo()
    for e in m.elementos:
        R = m._calcular_rotacion(e)
        assert np.array_equal(m.rotacion(e), R)
        assert np.array_equal(m._T(e), np.kron(np.eye(4), R))
        assert np.array_equal(m._k(e), m.k_local(e, m.longitud(e)))


def test_barras_con_los_mismos_nodos_no_se_confunden():
    """Misma pareja de nodos con otro eje u otra sección: no comparten giro ni rigidez."""
    m = _modelo()
    a, b = Elemento3D(1, 2, **B), Elemento3D(1, 2, **B, eje_ref=(0.0, 1.0, 0.0))
    c = Elemento3D(1, 2, **{**B, "Iz": 5e-3})
    assert not np.allclose(m.rotacion(a), m.rotacion(b))
    assert not np.allclose(m._k(a), m._k(c))


def test_solo_lectura():
    m = _modelo()
    with pytest.raises(ValueError):
        m.rotacion(m.elementos[0])[0, 0] = 9.0


def test_equilibrio_tras_varios_casos():
    m = _modelo()
    for q in (-10.0, -25.0):
        r = m.resolver(Caso3D("q", uniformes={1: (0.0, 0.0, q)}))
        assert r.reacciones[0][2] == pytest.approx(-q * m.longitud(m.elementos[1]))
