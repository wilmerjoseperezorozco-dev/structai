"""Lote 17 (#444): si el afinado puede contarse dos veces, el avalúo queda marcado para revisión."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import SolicitudAvaluo, avaluo  # noqa: E402
from tests.test_avaluo import CASO_A  # noqa: E402


def test_afinado_doble_marca_el_borde():
    r = avaluo(SolicitudAvaluo(**CASO_A))
    d = avaluo(SolicitudAvaluo(**CASO_A, elementos=[dict(componente="piso.baldosa_ceramica_20mm_mortero_25mm")]))
    assert r.en_borde_dominio is False
    assert d.en_borde_dominio is True and any("dos veces" in a for a in d.advertencias)
