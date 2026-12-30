"""Lote 15 de la auditoría (#691): una dotación sobre el Art. 43 queda marcada como no apta."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import CaudalesRequest, calcular_caudales  # noqa: E402


def _c(dot, altura=2000.0):
    return calcular_caudales(CaudalesRequest(poblacion_diseno=12500, altura_msnm=altura, dotacion_manual=dot, perdidas_pct=25))


@pytest.mark.parametrize("altura,tope", [(999.999, 140), (1000, 130), (2000, 130), (2000.001, 120)])
def test_frontera_de_la_tabla_1(altura, tope):
    assert _c(tope, altura).cumple_dotacion_maxima is True and _c(tope, altura).dotacion_maxima_lhd == tope
    r = _c(tope + 0.4, altura)
    assert r.cumple_dotacion_maxima is False and any(a.startswith("NO APTO") and f"{tope + 0.4:g}" in a for a in r.advertencias)


def test_sin_dotacion_usa_el_tope_y_cumple():
    assert calcular_caudales(CaudalesRequest(poblacion_diseno=5000, altura_msnm=10)).cumple_dotacion_maxima is True
