"""#726: la separación de estribos sale de posiciones marcadas a mano; no hay detección ni confianza inventada."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src.contrato_api import resultados_estribos
from src.models import InspeccionEstribosResponse
from src.vision_engine import InfracortexVisionSensor


def test_posiciones_manuales_sin_confianza_inventada_726():
    sensor = InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0)
    dets, seps = sensor.analizar(np.full((300, 300, 3), 45, dtype=np.uint8), [10, 80, 150])
    assert all(d.confianza is None and d.procedencia == "manual" for d in dets)
    c = resultados_estribos(seps, 75.0, 1.0)["separacion_estribos"]
    assert any("Medición manual" in a for a in c.advertencias)
    assert not any("detectadas en la imagen" in s for s in c.supuestos)
    assert InspeccionEstribosResponse.model_fields["procedencia_posiciones"].default == "manual"


@pytest.mark.parametrize("kw", [dict(s_max_diseno_mm=0.0), dict(escala_mm_por_px=-1.0), dict(escala_mm_por_px=float("nan"))])
def test_escala_y_limite_invalidos_726(kw):
    with pytest.raises(ValueError):
        InfracortexVisionSensor(**{**dict(s_max_diseno_mm=75.0, escala_mm_por_px=1.0), **kw})


@pytest.mark.parametrize("marcas", [[40, 40, 40], [10, 80, 80.4]])
def test_marcas_repetidas_se_rechazan_726(marcas):
    """Tres marcas en el mismo sitio daban separación 0 mm y «CUMPLE»."""
    with pytest.raises(ValueError, match="mismo sitio"):
        InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0).analizar(np.zeros((300, 300, 3), dtype=np.uint8), marcas)
