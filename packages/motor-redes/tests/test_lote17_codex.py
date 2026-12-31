"""Lote 17 (#559): el error acumulado en pasos anteriores no inventa un vaciado."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.test_lote15_codex import _exacta, _r, _sim  # noqa: E402


@pytest.mark.parametrize("paso,n", [(500.0, 2), (250.0, 4), (200.0, 5)])
def test_dos_pasos_largos_no_inventan_el_vaciado(paso, n):
    h = _exacta(1000.0, _r())                                    # 3,94 m: por encima del mínimo de 3,7
    s = _sim(paso, n, minimo=3.7)
    assert s["completo"] is True and [p["t_s"] for p in s["pasos"]] == [i * paso for i in range(n + 1)]
    if s["subpasos_por_paso"] > 1:                               # el evento obligó a repetir con el método afinado
        assert s["pasos"][-1]["tanques"]["T"]["nivel_m"] == pytest.approx(h, abs=0.01)
    else:
        assert s["pasos"][-1]["tanques"]["T"]["nivel_m"] > 3.7


def test_un_vaciado_real_se_sigue_anunciando():
    s = _sim(500.0, 4, minimo=3.0)
    t = float(s["eventos"][0].split("hacia t = ")[1].split(" s")[0])
    assert s["completo"] is False and _exacta(t, _r()) == pytest.approx(3.0, abs=0.05)
