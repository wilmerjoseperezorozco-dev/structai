"""Lote 15 (#559): un paso largo no anuncia un vaciado que no ocurre."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.periodo import simular_periodo  # noqa: E402

NODOS = [{"id": "T", "cota_m": 0.0}, {"id": "R", "cota_m": 0.0, "carga_fija_m": 0.0}]
TRAMOS = [{"id": "p", "desde": "T", "hasta": "R", "longitud_m": 100.0, "diametro_m": 0.2, "c_hw": 130.0}]


def _sim(paso, n, minimo=3.0):
    t = {"id": "T", "cota_fondo_m": 0.0, "area_m2": 20.0, "nivel_inicial_m": 10.0, "nivel_min_m": minimo, "nivel_max_m": 12.0}
    return simular_periodo(NODOS, TRAMOS, tanques=[t], paso_s=paso, n_pasos=n)


def _exacta(t, minimo_r):
    b = 1 / 1.852                                        # A·dh/dt = −(h/r)^b
    return (10 ** (1 - b) - (1 - b) * t / (20.0 * minimo_r ** b)) ** (1 / (1 - b))


def _r():
    q = -_sim(1.0, 1)["pasos"][0]["tanques"]["T"]["caudal_entrada_m3s"]
    return 10.0 / q ** 1.852


def test_el_paso_de_1000_s_ya_no_inventa_el_vaciado():
    s = _sim(1000.0, 1)
    assert s["completo"] is True and s["eventos"] == [] and s["pasos_divididos_s"] == [0.0]
    h = _exacta(1000.0, _r())
    assert h == pytest.approx(3.940005, abs=2e-3) and s["pasos"][-1]["tanques"]["T"]["nivel_m"] == pytest.approx(h, abs=0.05)


def test_un_vaciado_real_se_confirma_y_dice_cuando():
    s = _sim(2000.0, 1)
    assert s["completo"] is False and "se vacía" in s["eventos"][0]
    t = float(s["eventos"][0].split("hacia t = ")[1].split(" s")[0])
    assert _exacta(t, _r()) == pytest.approx(3.0, abs=0.1)


def test_un_paso_fino_no_se_divide():
    s = _sim(10.0, 100)
    assert s["pasos_divididos_s"] == [] and s["pasos"][-1]["tanques"]["T"]["nivel_m"] == pytest.approx(3.94, abs=0.02)
