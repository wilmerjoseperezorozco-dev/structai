"""#1364: una sola Hazen-Williams, cotejada con la forma publicada por EPANET y sin copias en los motores."""
import math
import re
from pathlib import Path

import pytest

from contrato_motor import hazen_williams as hw

PAQUETES = Path(__file__).resolve().parents[2]
PIE, PIE3 = 0.3048, 0.0283168466


def _epanet_m(q_m3s, largo_m, c, d_m):
    """EPANET 2.2 User Manual, Tabla 3.1, en pies y ft³/s; se convierte solo la entrada y la salida."""
    return 4.727 * c ** -1.852 * (d_m / PIE) ** -4.871 * (largo_m / PIE) * (q_m3s / PIE3) ** 1.852 * PIE


@pytest.mark.parametrize("d", [0.05, 0.2, 0.6, 1.2])
@pytest.mark.parametrize("c", [90.0, 130.0, 150.0])
def test_coincide_con_epanet_y_queda_del_lado_de_mas_perdida(d, c):
    q = 1.2 * 0.785398 * d * d
    razon = hw.perdida_m(q, 500.0, c, d) / _epanet_m(q, 500.0, c, d)
    assert 1.0 < razon < 1.0005


def test_el_coeficiente_equivalente_es_la_inversa():
    h = hw.perdida_m(0.03, 800.0, 137.0, 0.2)
    assert hw.coeficiente_equivalente(h, 0.03, 800.0, 0.2) == pytest.approx(137.0)


def test_ningun_motor_conserva_una_copia_de_la_formula():
    patron = re.compile(r"\*\*\s*\(?-?4\.87|\b10\.67\d*\s*\*")
    assert patron.search("10.67 * L / (C ** 1.852 * D ** 4.871)")
    propio = PAQUETES / "contrato-motor" / "contrato_motor" / "hazen_williams.py"
    copias = [str(f.relative_to(PAQUETES)) for f in PAQUETES.glob("*/src/**/*.py") if f != propio and patron.search(f.read_text(encoding="utf-8"))]
    assert copias == []


@pytest.mark.parametrize("args", [(math.inf, 100, 150, .1), (1, math.inf, 150, .1), (1, 100, math.inf, .1), (1, 100, 150, math.inf), (math.nan, 100, 150, .1)])
def test_perdida_rechaza_no_finitos(args):
    with pytest.raises(ValueError, match="finitos"):
        hw.perdida_m(*args)


@pytest.mark.parametrize("args", [(-1, .01, 100, .1), (0, .01, 100, .1), (math.inf, .01, 100, .1), (1, 0, 100, .1), (1, .01, 0, .1)])
def test_no_hay_coeficiente_sin_perdida_ni_flujo(args):
    with pytest.raises(ValueError, match="despejar C"):
        hw.coeficiente_equivalente(*args)
