"""#706: sin avance ganado no se puede decir «0 meses de retraso»."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.ml_engine import predict_completion_date
from src.models import Snapshot


@pytest.mark.parametrize("pv, indice, definido", [(100.0, 0.0, True), (0.0, None, False)])
def test_sin_avance_no_hay_fecha(pv, indice, definido):
    r = predict_completion_date([Snapshot("P1", pv, 0.0, 100.0, 90.0, 10.0, 10.0, 0, 1000.0)], 10)
    assert r["delay_months"] is None and r["revised_duration"] is None
    assert r["indice_spi_pct"] == indice and r["spi_definido"] is definido
