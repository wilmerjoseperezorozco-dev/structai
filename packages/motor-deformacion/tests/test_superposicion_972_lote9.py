"""#972: los extremos de una superposición no se pueden perder porque las cargas caigan entre nodos del barrido."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import beam_theory as bt  # noqa: E402

L, EI = 10.0, 2e8


def test_tres_cargas_entre_dos_nodos():
    # +100, −200, +100 kN en 5,001; 5,002 y 5,003 m: resultante y momento nulos; M(5,002) = −100 N·m y V = ∓100 kN entre ellas
    r = bt.superponer([bt.simple_puntual(p, a, L, EI) for p, a in ((1e5, 5.001), (-2e5, 5.002), (1e5, 5.003))], L)
    assert abs(r.M(5.002)) == pytest.approx(100, rel=1e-6)
    assert r.momento_max == pytest.approx(100, rel=1e-6)            # antes 8,7e−11
    assert r.cortante_max == pytest.approx(1e5, rel=1e-6)           # antes 7,3e−12


@pytest.mark.parametrize("a", [0.0013, 3.3333, 5.0, 9.9987])
def test_una_carga_da_el_maximo_exacto(a):
    P, b = 1e5, L - a
    assert bt.superponer([bt.simple_puntual(P, a, L, EI)], L).momento_max == pytest.approx(P * a * b / L, rel=1e-9)
    # empotrada-empotrada: |M| máximo = P·a·b²/L² o P·a²·b/L² en el apoyo más cercano (o 2P·a²·b²/L³ bajo la carga, menor)
    assert bt.empotrada_empotrada_puntual_a(P, a, L, EI).momento_max == pytest.approx(P * a * b * max(a, b) / L ** 2, rel=1e-9)
    v = bt.superponer([bt.cantilever_puntual(P, a, L, EI), bt.cantilever_puntual(-P, a, L, EI)], L)
    assert v.momento_max == pytest.approx(0, abs=1e-6) and v.cortante_max == pytest.approx(0, abs=1e-6)
