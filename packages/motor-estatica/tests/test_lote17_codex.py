"""Lote 17 (#1238): la catenaria con flecha muy pequeña no pierde precisión."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.cables import resolver  # noqa: E402
from src.schemas_f3 import CableCatenaria  # noqa: E402


@pytest.mark.parametrize("d", [1.0, 1e-2, 1e-4, 1e-6])
def test_con_flecha_pequena_tiende_a_la_parabola(d):
    L, w = 100.0, 0.02
    v = resolver(CableCatenaria(modo="catenaria", apoyo_a=dict(x=0, y=0), apoyo_b=dict(x=L, y=0), w0_kn_m=w, flecha_m=d))
    h = next(getattr(v, n) for n in ("h_kn", "H_kn", "tension_horizontal_kn") if hasattr(v, n))
    assert h == pytest.approx(w * L ** 2 / (8 * d), rel=1e-3 if d == 1.0 else 1e-6)       # H = wL²/8d
