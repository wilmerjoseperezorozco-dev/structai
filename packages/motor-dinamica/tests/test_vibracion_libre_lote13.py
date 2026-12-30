"""El pico puede llegar después del registro (#1357, #1241). Referencias calculadas aparte."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from src.contrato_api import edificio_contrato, elastoplastico_contrato
from src.schemas_f2 import Acelerograma
from src.schemas_f3 import SolicitudEdificioCortante, SolicitudElastoplastico

PULSO = Acelerograma(paso_s=0.02, valores=[0.0, 1.0, 0.0], unidad="m/s2", fuente="Pulso triangular de prueba")


def test_edificio_incluye_el_pico_posterior_al_registro():
    r = edificio_contrato(SolicitudEdificioCortante(masas_kg=[1000.0], rigideces_n_m=[1.0e5], razon_amortiguamiento=0.0, acelerograma=PULSO))
    assert r.valor.tiempo.desplazamiento_max_m[0] == pytest.approx(0.00199334, rel=2e-3)
    assert r.valor.tiempo.cortante_basal_max_n == pytest.approx(199.334, rel=2e-3)


def test_inelastico_sin_fluencia_da_el_mismo_pico_que_el_elastico():
    s = SolicitudElastoplastico(sistema=dict(masa_kg=1000.0, rigidez_n_m=1.0e5, razon_amortiguamiento=0.0), acelerograma=PULSO,
                                resistencia="fuerza_fluencia", fuerza_fluencia_n=1.0e6, rigidez_post_fluencia_relativa=0.0)
    assert elastoplastico_contrato(s).valor.desplazamiento_max_m == pytest.approx(0.00199334, rel=2e-3)
