"""Lote 17 (#549): un piso o una losa repetidos se rechazan."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import SolicitudEvaluacionExistente  # noqa: E402
from tests.test_motor_existentes import CASO  # noqa: E402

D = dict(id="L1", deflexion_calculada=8.0, deflexion_permitida=12.5)


@pytest.mark.parametrize("k", [dict(pisos=[CASO["pisos"][0]] * 2), dict(deflexiones=[D, D])])
def test_repetidos(k):
    with pytest.raises(ValueError, match="repetid"):
        SolicitudEvaluacionExistente(**{**CASO, **k})
