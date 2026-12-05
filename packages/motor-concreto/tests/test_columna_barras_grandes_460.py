"""#460 F3: barras #9–#11 en `disenar_columna` (C.7.10.5.1 para el estribo; #14/#18 fuera por C.12.14.2.1)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src import columna as col
from src.columna import DemandaColumna, disenar_columna
from src.viga import Materiales, admite_traslapo

M = Materiales(28.0, 420.0, 420.0)
BARRAS_ANTES = ("5", "6", "7", "8")


def _dem(P=(600.0,), Ms=((60.0, 60.0),), V=60.0):
    P = np.array(P)
    return DemandaColumna(P=P, M_ns=np.array(((20.0, 20.0),)), M_s=np.array(Ms), V=V, V_sismo=V, delta_s=1.0,
                          k_lu_max_m=2.6, lu_min_m=2.6, lu_max_m=2.6, beta_dns=0.7, nudos=(), P_sismo=P)


def test_barras_col_llega_a_11_sin_14_ni_18():
    assert col.BARRAS_COL == ("5", "6", "7", "8", "9", "10", "11")
    assert all(admite_traslapo(d) for d in col.BARRAS_COL)         # C.12.14.2.1: las de columna se traslapan


@pytest.mark.parametrize("nivel,h", [("DMI", 500.0), ("DMO", 500.0), ("DES", 500.0), ("DES", 700.0)])
def test_disenos_con_5_a_8_quedan_identicos(monkeypatch, nivel, h):
    """Criterio 1: el conjunto nuevo contiene, sin cambios, todos los diseños que existían."""
    dem = _dem(P=(1500.0,), Ms=((250.0, 250.0),), V=150.0)
    nuevos = disenar_columna(h, h, dem, nivel, M, mnb_int=150.0, mnb_ext=90.0)
    monkeypatch.setattr(col, "BARRAS_COL", BARRAS_ANTES)
    antes = disenar_columna(h, h, dem, nivel, M, mnb_int=150.0, mnb_ext=90.0)
    assert antes
    assert [d for d in nuevos if d.dia in BARRAS_ANTES] == antes


def test_barra_11_nunca_con_estribo_3_c_7_10_5_1():
    """C.7.10.5.1: barras longitudinales #11 piden estribo #4 como mínimo; #9 y #10 admiten #3."""
    dem = _dem(P=(3000.0,), Ms=((500.0, 500.0),), V=200.0)
    r = disenar_columna(700, 700, dem, "DMO", M)
    usados = {(d.dia, d.estribo) for d in r}
    assert ("11", "3") not in usados
    assert ("11", "4") in usados
    assert ("9", "3") in usados or ("10", "3") in usados
