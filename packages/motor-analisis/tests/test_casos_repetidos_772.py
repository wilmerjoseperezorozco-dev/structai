import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudPortico


def test_nombres_de_caso_repetidos_se_rechazan():
    base = dict(nodos=[(0, 0), (4, 0)], elementos=[], apoyos={0: (True, True, True)})
    casos = [dict(nombre="D"), dict(nombre="D")]
    with pytest.raises(ValidationError, match="repetidos"):
        SolicitudPortico(**{**base, "casos": casos})
