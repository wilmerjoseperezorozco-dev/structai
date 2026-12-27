"""#1566: una cuenca no puede entregar más agua que la que recibe."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from contrato_motor.balance_hidrico import area_incompatible, escorrentia_mm  # noqa: E402


def test_un_metro_cubico_sobre_un_km2():
    assert escorrentia_mm(1.0, 1.0) == pytest.approx(31557.6)


def test_el_magdalena_no_cabe_en_catorce_km2_pero_si_en_su_cuenca():
    # Órdenes de magnitud del bajo Magdalena: unos 7.000 m³/s, 250.000 km² y 2.000 mm de lluvia.
    assert area_incompatible(7000, 14, 2000)
    assert not area_incompatible(7000, 250_000, 2000)


def test_el_margen_se_aplica_justo():
    q = 2000 / 31557.6 * 100      # escorrentía igual a la lluvia
    assert not area_incompatible(q * 1.19, 100, 2000) and area_incompatible(q * 1.21, 100, 2000)


@pytest.mark.parametrize("a", [(float("nan"), 1, 1), (1, 0, 1), (-1, 1, 1), (1, 1, 0), (1, 1, float("inf"))])
def test_rechaza_entradas_imposibles(a):
    with pytest.raises(ValueError):
        area_incompatible(*a)


def test_falta_agua():
    from contrato_motor.balance_hidrico import falta_agua
    # 1 m³/s sobre 100 km² son 315,6 mm al año
    assert falta_agua(1.0, 100.0, 3200.0) and not falta_agua(1.0, 100.0, 3100.0)
    with pytest.raises(ValueError):
        falta_agua(1.0, 100.0, 0.0)
