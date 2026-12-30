"""Lote 17 (#333, #559, #1269): punzonamiento con la presión de cada sitio, Q sin cortante y nudos que no pasan."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from types import SimpleNamespace  # noqa: E402

import numpy as np  # noqa: E402

from src import contrato_punta_a_punta as p2p  # noqa: E402
from src import transicion_cimentacion_3d as tr  # noqa: E402
from src.segundo_orden import Q_MAX, q_entrepisos  # noqa: E402


def test_la_presion_bajo_la_columna_es_la_lineal_del_sitio():
    res = (1000.0, 1000.0, 500.0)
    esquinas = [tr.presion_bajo(res, 10, 10, x, y) for x in (-5, 5) for y in (-5, 5)]
    assert (max(esquinas), min(esquinas)) == pytest.approx(tr.presiones_losa([res], 10.0, 10.0))
    assert tr.presion_bajo(res, 10, 10, 0, 0) == pytest.approx(10.0)          # en el centro, P/A
    # borde abierto con d = 600 y voladizo 100: el centroide se corre (300 − 100)/2 = 100 mm al interior
    assert tr._hacia_adentro(0.0, [0.0, 5.0], True, 600, 100) == pytest.approx(0.1)
    assert tr._hacia_adentro(5.0, [0.0, 5.0], True, 600, 100) == pytest.approx(4.9)
    assert tr._hacia_adentro(5.0, [0.0, 5.0], False, 600, 100) == 5.0


def test_deriva_sin_cortante_no_es_un_q_nulo():
    q = q_entrepisos([1000.0, 500.0], [0.0, 0.0], [0.01, 0.02], [3.0, 3.0])
    assert np.all(np.isinf(q)) and np.all(q > Q_MAX)
    assert np.all(q_entrepisos([1000.0], [0.0], [0.0], [3.0]) == 0)


def test_un_nudo_que_no_pasa_detiene_la_cartilla(monkeypatch):
    from tests.test_punta_a_punta_1269 import DES
    real = p2p._nudos

    def malos(p, ev):
        n = real(p, ev)
        return [n[0].model_copy(update={"refuerzo_cumple": False}), *n[1:]]
    monkeypatch.setattr(p2p, "_nudos", malos)
    r = p2p.punta_a_punta_contrato(p2p.SolicitudPuntaAPunta(**DES))
    assert r.valor.completo is False and r.valor.fase_detenida == "cartilla" and "refuerzo transversal" in r.model_dump_json()


def test_solo_el_nudo_exterior_exige_anclaje():
    n = dict(piso=1, utilizacion_cortante=None, refuerzo_cumple=True, anclaje_cumple=False)
    assert p2p.nudos_que_no_cumplen([SimpleNamespace(**n, tipo="interior")]) == []
    assert "anclaje" in p2p.nudos_que_no_cumplen([SimpleNamespace(**n, tipo="exterior")])[0]
