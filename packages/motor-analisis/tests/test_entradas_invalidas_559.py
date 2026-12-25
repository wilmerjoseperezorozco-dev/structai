"""Los solvers rechazan geometría y propiedades no finitas aunque se llamen sin la API (#682)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.portico import Elemento, Nodo, Portico  # noqa: E402

EMP = {0: (True, True, True)}


@pytest.mark.parametrize("malo", [float("nan"), float("inf")])
def test_portico_2d(malo):
    ok = Elemento(0, 1, 2e7, 0.09, 6.75e-4)
    Portico([Nodo(0.0, 0.0), Nodo(0.0, 3.0)], [ok], EMP)
    with pytest.raises(ValueError, match="finit"):
        Portico([Nodo(0.0, 0.0), Nodo(malo, 3.0)], [ok], EMP)
    with pytest.raises(ValueError, match="finit"):
        Portico([Nodo(0.0, 0.0), Nodo(0.0, 3.0)], [Elemento(0, 1, malo, 0.09, 6.75e-4)], EMP)


@pytest.mark.parametrize("malo", [float("nan"), float("inf")])
def test_portico_3d(malo):
    from src.portico3d import Elemento3D, Nodo3D, Portico3D
    ap = {0: (True,) * 6}

    def arma(x=0.0, E=2e7):
        return Portico3D([Nodo3D(0.0, 0.0, 0.0), Nodo3D(x, 0.0, 3.0)], [Elemento3D(0, 1, E=E, G=8e6, A=0.09, Iy=6.75e-4, Iz=6.75e-4, J=1e-3)], ap)
    arma()
    with pytest.raises(ValueError, match="finit"):
        arma(x=malo)
    with pytest.raises(ValueError, match="finit"):
        arma(E=malo)
