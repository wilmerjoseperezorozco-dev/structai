"""Lote I de la auditoría Codex: #727 (membrana Q4 plegada entre puntos de Gauss), #728 (Ax sin convergencia) y #747
(P-Δ de A.6.2.3 incluido en la deriva de FHE y espectral, o deriva NO verificada con Qi > 0,30)."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import numpy as np
import pytest

from src.modal3d import espectral
from src.portico3d import k_membrana
from src.sismo3d import Piso, analizar_fhe, factor_p_delta
from tests.test_modal3d import _cortante, _pisos
from tests.test_portico3d import _un_piso

E, NU, T = 2.5e7, 0.2, 0.2


# ── #727 ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _mapa_del_issue():
    """x = ξ + 0,8ξη, y = η + 0,8ξη: det(J) = 1 + 0,8ξ + 0,8η > 0 en los 4 puntos de Gauss, −0,6 en (−1, −1)."""
    return np.array([[xi + 0.8 * xi * eta, eta + 0.8 * xi * eta] for xi, eta in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def test_727_det_positivo_en_gauss_pero_negativo_en_esquina():
    g = 1 / math.sqrt(3)
    assert min(1 + 0.8 * a + 0.8 * b for a in (-g, g) for b in (-g, g)) == pytest.approx(1 - 1.6 / math.sqrt(3))
    assert 1 - 1.6 / math.sqrt(3) > 0 and 1 - 0.8 - 0.8 < 0


def test_727_membrana_plegada_se_rechaza_antes_de_formar_k():
    with pytest.raises(ValueError, match="esquina"):
        k_membrana(_mapa_del_issue(), E, NU, T)


@pytest.mark.parametrize("xy", [
    [[0, 0], [2, 0], [2, 1], [0, 1]],                    # rectángulo
    [[0, 0], [4, 0], [3, 2], [1, 2]],                    # trapecio convexo
    [[0, 0], [1e-3, 0], [1e-3, 1e-3], [0, 1e-3]],        # pequeño pero no degenerado
])
def test_727_cuadrilateros_validos_conservan_simetria_y_tres_modos_rigidos(xy):
    K = k_membrana(np.array(xy, float), E, NU, T)
    assert np.allclose(K, K.T, rtol=1e-9, atol=1e-6 * np.abs(K).max())
    w = np.linalg.eigvalsh(K)
    assert w.min() > -1e-8 * w.max()
    assert int(np.sum(w < 1e-8 * w.max())) == 3


@pytest.mark.parametrize("xy", [
    [[0, 0], [0, 1], [2, 1], [2, 0]],                    # horario
    [[0, 0], [2, 0], [0.5, 0.5], [0, 2]],                # cóncavo
    [[0, 0], [2, 0], [0, 1], [2, 1]],                    # autointersección (pajarita)
    [[0, 0], [2, 0], [2, 0], [0, 1]],                    # nodos repetidos
])
def test_727_geometrias_inadmisibles(xy):
    with pytest.raises(ValueError):
        k_membrana(np.array(xy, float), E, NU, T)


# ── #728 ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _irregular():
    m, _ = _un_piso(Is={(1, 0): 0.02, (1, 1): 0.02}, xs=(0.0, 12.0), ys=(0.0, 2.0))
    return m, [Piso("P1", 3.0, 12.0, 2.0, 100.0)]


def test_728_sin_convergencia_falla_en_vez_de_mezclar_iteraciones():
    m, p = _irregular()
    r = analizar_fhe(m, p, [100.0], [100.0], "general", False)
    assert r["irregularidad_torsional"] != "ninguna" and r["iteraciones_Ax"] >= 2
    with pytest.raises(ValueError, match="no convergió"):
        analizar_fhe(m, p, [100.0], [100.0], "general", False, max_iter=r["iteraciones_Ax"] - 1)


def test_728_convergencia_reporta_el_ax_con_que_se_calculo():
    m, p = _irregular()
    r = analizar_fhe(m, p, [100.0], [100.0], "general", False)
    otra = analizar_fhe(m, p, [100.0], [100.0], "general", False, max_iter=r["iteraciones_Ax"])
    assert otra["Ax"] == r["Ax"] and otra["derivas"] == r["derivas"]


# ── #747 FHE ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _fhe_con_q(q_obj):
    """Un piso con deriva de primer orden δ = Fs/(4k); P se elige para que Qi = P·δ/(Fs·h) = q_obj."""
    m, _ = _un_piso()
    r0 = analizar_fhe(m, [Piso("P1", 3.0, 6.0, 4.0, 1.0)], [100.0], [100.0], "general", False)
    d = r0["derivas"][0]["deriva_cm_m"]
    P = q_obj * 100.0 * 3.0 / d
    return analizar_fhe(m, [Piso("P1", 3.0, 6.0, 4.0, P)], [100.0], [100.0], "general", False), r0


@pytest.mark.parametrize("q", [0.05, 0.10])
def test_747_qi_hasta_010_conserva_primer_orden(q):
    r, r0 = _fhe_con_q(q)
    f = r["derivas"][0]
    assert f["Qi"] == pytest.approx(q) and f["deriva_p_delta_m"] == 0.0 and f["p_delta"] == "no"
    assert r["uso_max_limite"] == pytest.approx(r0["uso_max_limite"]) and r["estado_p_delta"] == "no_requerido"


@pytest.mark.parametrize("q", [0.1001, 0.2, 0.3])
def test_747_qi_entre_010_y_030_suma_delta_pd(q):
    r, r0 = _fhe_con_q(q)
    f = r["derivas"][0]
    assert f["deriva_p_delta_m"] == pytest.approx(f["deriva_cm_m"] * q / (1 - q))
    assert r["uso_max_limite"] == pytest.approx(r0["uso_max_limite"] / (1 - q))
    assert f["factor_fuerzas_p_delta"] == pytest.approx(1 / (1 - q)) and r["estado_p_delta"] == "incluido"


def test_747_primer_orden_pasa_y_p_delta_cambia_el_veredicto():
    m, _ = _un_piso()
    r0 = analizar_fhe(m, [Piso("P1", 3.0, 6.0, 4.0, 1.0)], [100.0], [100.0], "general", False)
    fs = 0.9 / r0["uso_max_limite"] * 100.0                      # primer orden: uso 0,90
    d = r0["derivas"][0]["deriva_cm_m"] * fs / 100.0
    r = analizar_fhe(m, [Piso("P1", 3.0, 6.0, 4.0, 0.25 * fs * 3.0 / d)], [fs], [fs], "general", False)
    assert r["uso_max_limite"] == pytest.approx(0.9 / 0.75) and r["cumple_deriva"] is False


@pytest.mark.parametrize("q", [0.3001, 0.5])
def test_747_qi_mayor_030_no_emite_cumplimiento(q):
    r, _ = _fhe_con_q(q)
    assert r["derivas"][0]["p_delta"] == "inestable" and r["derivas"][0]["factor_fuerzas_p_delta"] is None
    assert r["cumple_deriva"] is None and r["estado_p_delta"] == "inestable_no_verificado"


@pytest.mark.parametrize("q", [float("nan"), float("inf"), -0.1, True])
def test_747_factor_fuerzas_solo_con_qi_finito_y_valido(q):
    with pytest.raises(ValueError, match="Qi"):
        factor_p_delta(q)


# ── #747 espectral ───────────────────────────────────────────────────────────────────────────────────────────────────
K1 = 12 * 2.5e7 * 0.002 / 27                                     # rigidez de una columna de _cortante


def _esp(W):
    m = _cortante()
    return espectral(m, _pisos(1, W=W), lambda T: 0.3, (1.0, 1.0), "regular", "general", False)


@pytest.mark.parametrize("q", [0.05, 0.2, 0.35])
def test_747_espectral_incluye_delta_pd_o_se_abstiene(q):
    W = q * 4 * K1 * 3.0                                          # Qi = W/(4k·h) en el edificio de cortante
    r = _esp(W)
    f = r["direcciones"]["x"]["pisos"][0]
    assert f["Qi"] == pytest.approx(q, rel=1e-6)
    d1 = f["deriva_cm_m"] - f["deriva_p_delta_m"]
    if q <= 0.10:
        assert f["deriva_p_delta_m"] == 0.0 and r["estado_p_delta"] == "no_requerido"
    elif q <= 0.30:
        assert f["deriva_p_delta_m"] == pytest.approx(d1 * q / (1 - q)) and r["estado_p_delta"] == "incluido"
        assert f["uso_limite_cm"] == pytest.approx(d1 / (1 - q) / 3.0 / r["limite_deriva"])
    else:
        assert f["p_delta"] == "inestable" and r["estado_p_delta"] == "inestable_no_verificado"
