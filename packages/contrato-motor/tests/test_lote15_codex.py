"""Lote 15 (#1245): un punto sin carga no agranda la escala de momentos."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from contrato_motor.equilibrio import equilibrio_2d  # noqa: E402


def test_punto_nulo_lejano():
    par = [(0, 0, 0, 100, 0), (1, 0, 0, -100, 0)]
    a, b = equilibrio_2d(par, []), equilibrio_2d(par + [(1e9, 0, 0, 0, 0)], [])
    assert a.cierra is False and b == a
    assert equilibrio_2d([(3, 3, 0, 0, 0)], []).cierra is True
