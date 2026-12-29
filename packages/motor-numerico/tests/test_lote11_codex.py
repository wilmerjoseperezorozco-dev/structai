"""Lote 11 de la auditoría (#136, #1245, #1357): serie de Terzaghi en tiempos cortos, desbordes y límite de estabilidad."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import diferencias  # noqa: E402


@pytest.mark.parametrize("tv", [1e-16, 1e-12, 1e-8, 1e-4])
def test_tiempo_corto_sigue_la_asintota(tv):
    assert diferencias.grado_exacto(tv) == pytest.approx(2 * math.sqrt(tv / math.pi), rel=1e-12)


def test_las_dos_expresiones_empalman():
    a, b = diferencias.grado_exacto(1e-3 * (1 - 1e-12)), diferencias.grado_exacto(1e-3)
    assert a == pytest.approx(b, rel=1e-9)


def test_r_mayor_que_un_medio_es_inestable_aunque_no_se_note():
    assert diferencias.explicito(0.02, 0.51, 40)[3] is False          # r efectivo 0,5079: la corrida corta no alcanza a crecer
    assert diferencias.explicito(0.02, 0.5, 40)[3] is True
