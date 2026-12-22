"""#717: Ve por capacidad de una columna prismática (C.21.6.5.1) y su hipótesis declarada."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.columna import FACTOR_MPR, NOTA_EXTREMOS_IGUALES, DemandaColumna, curva, disenar_columna, mn_a
from src.viga import Materiales

M = Materiales(28.0, 420.0, 420.0)
PUS = (150.0, 600.0, 1400.0)


def _dem(nudos=()):
    p = np.array(PUS)
    return DemandaColumna(P=p, M_ns=np.full((3, 2), 10.0), M_s=np.full((3, 2), 40.0), V=30.0, V_sismo=30.0, delta_s=1.0,
                          k_lu_max_m=2.6, lu_min_m=2.4, lu_max_m=2.6, beta_dns=0.7, nudos=nudos, P_sismo=p)


def _ve(d):
    return next(v for v in d.verificaciones if v.nombre.startswith("Cortante φ"))


@pytest.mark.parametrize("nivel,factor", [("DES", FACTOR_MPR), ("DMO", 1.0)])
def test_ve_cubre_cualquier_par_de_axiales_en_los_extremos(nivel, factor):
    r = disenar_columna(450, 450, _dem(), nivel, M, mnb_int=80.0, mnb_ext=50.0)
    assert r
    for d in r:
        cv = curva(d.h, d.b, d.n_cara, d.dia, d.estribo, 40.0, M.fc, M.fy, factor, False)
        mpr = [mn_a(cv, p) for p in PUS]
        for inferior in mpr:
            for superior in mpr:
                for luz in (2.4, 2.6):
                    assert _ve(d).demanda + 1e-6 >= (inferior + superior) / luz
        assert NOTA_EXTREMOS_IGUALES in _ve(d).nota


def test_dmi_no_declara_una_hipotesis_que_no_usa():
    r = disenar_columna(450, 450, _dem(), "DMI", M)
    assert r and all(NOTA_EXTREMOS_IGUALES not in _ve(d).nota for d in r)
