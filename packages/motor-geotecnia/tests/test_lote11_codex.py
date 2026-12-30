"""Lote 11 de la auditoría (#1243): la compresión secundaria no puede quitar más vacíos de los que hay."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.inmediato import asentamiento_secundario  # noqa: E402


def test_la_secundaria_no_agota_los_vacios():
    base = dict(e0=0.5, espesor_m=5, t_fin_dias=1e5, t_primaria_dias=1e2)
    assert asentamiento_secundario(c_alfa=0.01, **base) == pytest.approx(5 * 0.03 / 1.5)
    with pytest.raises(ValueError, match="índice de vacíos"):
        asentamiento_secundario(c_alfa=0.5, **base)
