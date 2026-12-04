"""#492: δns (C.10.10.6, sin desplazamiento lateral) usa k ≤ 1 (C.10.10.6.3); el k ≥ 1 del pórtico con desplazamiento
(C.10.10.7.2) sigue gobernando la esbeltez kℓu/r y δs."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src.columna import (ESBELTEZ_SIN_EFECTO, PHI_RIGIDEZ, DemandaColumna, k_lu_sin_desplazamiento_m,
                         momentos_diseno)
from src.viga import Materiales

M = Materiales(fc=28.0, fy=420.0, fyt=420.0)
H = 400.0


def _dem(k_lu, lu=2.6, P=2000.0, Mns=100.0):
    return DemandaColumna(P=np.array([P]), M_ns=np.array([[Mns, Mns]]), M_s=np.zeros((1, 2)), V=10.0, V_sismo=0.0,
                          delta_s=1.0, k_lu_max_m=k_lu, lu_min_m=lu, lu_max_m=lu, beta_dns=0.6, nudos=())


def _mu_esperado(k_lu_ns_m, P=2000.0, Mns=100.0):
    ec = 4700 * math.sqrt(M.fc)
    pc = math.pi ** 2 * 0.4 * ec * H ** 4 / 12 / 1.6 / (k_lu_ns_m * 1000) ** 2 / 1e3
    return max(Mns, P * (15 + 0.03 * H) / 1e3) / (1 - P / (PHI_RIGIDEZ * pc))      # C.10.10.6.5 (#496)


def test_delta_ns_usa_k_sin_desplazamiento_c_10_10_6_3():
    """Pórtico con desplazamiento, k = 2: la esbeltez usa 2·ℓu, pero Pc de δns usa k = 1,0 (C.10.10.6.3)."""
    mu, esb = momentos_diseno(H, H, _dem(k_lu=5.2), M)
    assert esb == pytest.approx(5200 / (0.3 * H)) and esb > ESBELTEZ_SIN_EFECTO
    assert mu[0] == pytest.approx(_mu_esperado(2.6))
    assert mu[0] < _mu_esperado(5.2)                      # antes de #492 se magnificaba con 2·ℓu


def test_con_k_del_portico_desplazable_el_segundo_orden_pasaria_de_1_4_c_10_10_2_1():
    """Con ℓu = 5 m y Pu = 2000 kN, δns ≈ 2,04: el segundo orden pasa de 1,4 veces el primero y no se diseña."""
    assert momentos_diseno(H, H, _dem(k_lu=5.0, lu=5.0), M) is None          # δns ≈ 2,04 > 1,4 (C.10.10.2.1, #485)


def test_k_menor_que_1_del_ingeniero_se_respeta():
    dem = _dem(k_lu=0.8 * 6.0, lu=6.0, P=1200.0)                            # δns ≈ 1,39 ≤ 1,4
    assert k_lu_sin_desplazamiento_m(dem) == pytest.approx(4.8)
    mu, _ = momentos_diseno(H, H, dem, M)
    assert mu[0] == pytest.approx(_mu_esperado(4.8, P=1200.0))


def test_k_igual_a_1_no_cambia():
    mu, _ = momentos_diseno(H, H, _dem(k_lu=5.0, lu=5.0, P=1000.0), M)      # δns ≈ 1,34 ≤ 1,4
    assert mu[0] == pytest.approx(_mu_esperado(5.0, P=1000.0))
