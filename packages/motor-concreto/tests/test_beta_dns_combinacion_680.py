"""#680: βdns es el cociente de axial sostenida y axial mayorada de la MISMA combinación (C.10.10.6.2)."""
import dataclasses
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src import columna as c


def test_beta_por_combinacion():
    cd, cl = np.array([1.4, 1.2, 0.9]), np.array([0.0, 1.6, 0.0])
    b = c.beta_dns_por_combinacion(cd, 100.0, cd * 100 + cl * 50, 2)
    assert b == pytest.approx([1, 1, 0.6, 0.6, 1, 1])
    assert (c.beta_dns_por_combinacion(cd, 0.0, np.zeros(3), 1) == 1.0).all()


def test_segundo_orden_usa_el_beta_de_cada_punto():
    m = c.Materiales(fc=21.0, fy=420.0)
    d = c.DemandaColumna(P=np.array([600.0, 700.0]), M_ns=np.array([[40.0, 40.0], [40.0, 40.0]]), M_s=np.zeros((2, 2)), V=10.0,
                         V_sismo=0.0, delta_s=1.0, k_lu_max_m=4.0, lu_min_m=4.0, lu_max_m=4.0, beta_dns=np.array([1.0, 0.6]), nudos=())
    mc = c.segundo_orden(350.0, 350.0, d, m)[0]
    uno = c.segundo_orden(350.0, 350.0, dataclasses.replace(d, beta_dns=1.0), m)[0]
    otro = c.segundo_orden(350.0, 350.0, dataclasses.replace(d, beta_dns=0.6), m)[0]
    assert mc == pytest.approx([uno[0], otro[1]]) and uno[0] > otro[0]
