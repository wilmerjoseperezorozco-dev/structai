import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudCurva


def test_intervalo_diminuto_se_rechaza():
    SolicitudCurva(radio_m=100.0, deflexion_deg=60.0, pi_abscisa_m=500.0, intervalo_m=0.1)
    with pytest.raises(ValidationError, match="estacas"):
        SolicitudCurva(radio_m=100.0, deflexion_deg=60.0, pi_abscisa_m=500.0, intervalo_m=0.01)
    with pytest.raises(ValidationError, match="intervalo_m"):
        SolicitudCurva(radio_m=100.0, deflexion_deg=60.0, pi_abscisa_m=500.0, intervalo_m=1e-12)
