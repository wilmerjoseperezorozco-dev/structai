"""Simulador de sondeos adaptativos (#308): contrastes por un camino distinto al del propio modelo."""
import importlib.util
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import numpy as np
import pytest

_RUTA = os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "exploracion", "margen_sondeos.py")
_spec = importlib.util.spec_from_file_location("margen_sondeos", _RUTA)
ms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ms)

INICIALES = (0, 1, 2, 3)


@pytest.fixture(scope="module")
def largos():
    return ms.largo_requerido()


def test_suelo_mas_resistente_pide_menos_largo(largos):
    assert (np.diff(largos) <= 1e-9).all() and 3.0 < largos[-1] < largos[0] < 80.0


def test_la_posterior_sin_lente_es_la_de_kriging(largos):
    M = ms.Modelo(0.3, [30.0], False, largos)
    y = np.array([-0.3, 0.1, 0.2, -0.1])
    _, m, v = M.posterior(INICIALES, y[None])
    C, i = M.C[0], list(INICIALES)
    K = C[np.ix_(i, i)] + ms.RUIDO ** 2 * np.eye(4)
    assert m[0, 0] == pytest.approx(M.mu[0] + C[:, i] @ np.linalg.solve(K, y - M.mu[0][i]))
    assert v[0] == pytest.approx(np.diag(C) - np.einsum("ij,ji->i", C[:, i], np.linalg.solve(K, C[i])))


@pytest.mark.parametrize("lente", [False, True])
def test_la_perdida_prevista_es_la_que_se_paga_en_terrenos_simulados(largos, lente):
    r = ms.contraste_terrenos(ms.Modelo(0.3, [80.0], lente, largos), np.random.default_rng(1), INICIALES + (6, 11), 800)
    assert abs(r["real"] - r["previsto"]) < 4 * r["error_estandar"]
    assert 0.02 < r["pilotes_cortos"] < 0.07                 # la decisión apunta al percentil 95


@pytest.mark.parametrize("lente", [False, True])
def test_orden_de_las_estrategias(largos, lente):
    o = ms.lote(ms.Modelo(0.3, [80.0], lente, largos), np.random.default_rng(2))
    assert o["optimo"] <= o["goloso"] + 1e-6 and o["optimo"] <= o["mejor_fijo"] + 1e-6 <= o["max_duda"] + 2e-6
    assert o["optimo"] < o["sin_mas"] < o["largo_unico"]
    if not lente:                                            # sin lente la duda no depende de lo medido: adaptarse casi no aporta
        assert o["mejor_fijo"] - o["optimo"] < 0.005 * o["sin_mas"]


def test_un_solo_pilote_de_prueba_no_representa_un_lote_variable():
    r = np.random.default_rng(3)
    poco, mucho = (ms.pilote_de_prueba(c, 30.0, r) for c in (0.10, 0.30))
    assert poco["pilotes_cortos"] < 0.001 and 0.04 < mucho["pilotes_cortos"] < 0.08
    assert mucho["ahorro_con_variabilidad"] < poco["ahorro_con_variabilidad"] < poco["ahorro_h1"]
