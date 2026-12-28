"""#1004: bajo el agua σ'v crece con (γsat − γw)·Δz. Con γsat ≤ γw decrecía y el motor seguía calculando capacidad."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from src.arena_spt import EstratoSPT, capacidad_spt
from src.axial import GAMMA_W, Estrato, Pilote, capacidad_individual
from src.mixto import capacidad_mixta

P = Pilote(seccion="circular", ancho_m=0.5, longitud_m=5.0, tipo="excavado")
CASOS = {
    "drenado": lambda g, gs: capacidad_individual(
        [Estrato(espesor_m=15.0, gamma_kn_m3=g, gamma_sat_kn_m3=gs, comportamiento="drenado", c_kpa=0.0, phi_deg=32.0,
                 k_lateral=1.0, qp_ult_kpa=3000.0)], P, nivel_freatico_m=2.0, combinacion="cm_cv_normal"),
    "no_drenado": lambda g, gs: capacidad_individual(
        [Estrato(espesor_m=15.0, gamma_kn_m3=g, gamma_sat_kn_m3=gs, comportamiento="no_drenado", su_kpa=60.0)], P,
        nivel_freatico_m=2.0, combinacion="cm_cv_normal"),
    "spt": lambda g, gs: capacidad_spt(
        [EstratoSPT(espesor_m=15.0, gamma_kn_m3=g, gamma_sat_kn_m3=gs, n60=20.0, suelo="arena")], P, nivel_freatico_m=2.0,
        combinacion="cm_cv_normal"),
    "mixto": lambda g, gs: capacidad_mixta(
        [EstratoSPT(espesor_m=15.0, gamma_kn_m3=g, gamma_sat_kn_m3=gs, n60=20.0, suelo="arena")], P, nivel_freatico_m=2.0,
        combinacion="cm_cv_normal"),
}


@pytest.mark.parametrize("ruta", CASOS)
@pytest.mark.parametrize("g, gs", [(18.0, 8.0), (18.0, -5.0), (18.0, 0.0), (9.0, GAMMA_W), (18.0, 17.9), (18.0, math.nan),
                                   (18.0, math.inf), (1.0, True)])
def test_peso_saturado_imposible_se_rechaza(ruta, g, gs):
    with pytest.raises(ValueError, match="gamma_sat_kn_m3"):
        CASOS[ruta](g, gs)


@pytest.mark.parametrize("ruta", CASOS)
@pytest.mark.parametrize("g, gs", [(18.0, 18.0), (18.0, 20.0), (9.0, GAMMA_W + 0.01)])       # turba: apenas pesa más que el agua
def test_peso_saturado_posible_se_calcula(ruta, g, gs):
    assert CASOS[ruta](g, gs)
