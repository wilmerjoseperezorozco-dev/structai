"""Lote 15 (#1269): la longitud de corte nunca se acorta al agrupar."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_punta_a_punta import _techo_mm  # noqa: E402


@pytest.mark.parametrize("largo,sale", [(3.0, 3.0), (3.0004, 3.001), (3.001, 3.001), (2.9996, 3.0), (0.1 + 0.2, 0.3)])
def test_al_milimetro_hacia_arriba(largo, sale):
    assert _techo_mm(largo) == sale
