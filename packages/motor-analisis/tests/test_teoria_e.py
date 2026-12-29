"""Pruebas a mano del parámetro R_piso de la teoría E (validacion/teoria_e_rigidez.py)."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validacion"))
import teoria_e_rigidez as te  # noqa: E402


def test_flecha_viga_simple_timoshenko_igual_a_formula():
    # Viga simplemente apoyada, w = 1: δ = 5wS⁴/(384EI) + wS²/(8·GA_s)
    S, B, t, E = 12.0, 6.0, 0.10, 1.0e7
    G = E / (2 * (1 + te.NU))
    EI, GA = E * t * B**3 / 12, 5 / 6 * G * t * B
    esperado = 5 * S**4 / (384 * EI) + S**2 / (8 * GA)
    assert te.flecha_viga(S, B, t, E, [0.0, S]) == pytest.approx(esperado, rel=1e-3)


def test_flecha_voladizos_simetricos_del_nucleo():
    # Apoyos en L y 2L de una luz 3L: dos voladizos de L con el tramo central; la flecha máxima está en la punta.
    L, B, t, E = 5.0, 20.0, 0.10, 1.0e7
    d = te.flecha_viga(3 * L, B, t, E, [L, 2 * L])
    assert d > 0
    assert d < te.flecha_viga(3 * L, B, t, E, [0.0, 3 * L])     # voladizos cortos, más rígido que la luz completa


def test_deriva_voladizo_una_carga():
    # N = 1: deriva = flecha en la punta = F·H³/(3EI)
    EI, F = 2.0e6, 50.0
    assert te.deriva_muro_max(1, EI, [F]) == pytest.approx(F * te.H**3 / (3 * EI))


def test_deriva_voladizo_dos_cargas_superposicion():
    # N = 2, cargas F1 en H y F2 en 2H: u(H) = F1H³/3EI + F2H²(6H−H)/6EI; u(2H) = F1H²(6H−H)/6EI + F2(2H)³/3EI
    EI, F1, F2, H = 1.0e6, 10.0, 20.0, te.H
    u1 = F1 * H**3 / (3 * EI) + F2 * H**2 * (3 * 2 * H - H) / (6 * EI)
    u2 = F1 * H**2 * (3 * 2 * H - H) / (6 * EI) + F2 * (2 * H) ** 3 / (3 * EI)
    assert te.deriva_muro_max(2, EI, [F1, F2]) == pytest.approx(max(u1, u2 - u1))


def test_r_piso_crece_con_losa_delgada_y_muro_rigido():
    base = te.r_piso("extremos", "x", 6, 6.0, 5, 0.10, 0.5)
    assert te.r_piso("extremos", "x", 6, 6.0, 5, 0.05, 0.5) > base       # losa más delgada
    assert te.r_piso("extremos", "x", 6, 6.0, 5, 0.10, 0.5, tw=0.30) > base  # muro más rígido
    assert te.r_piso("extremos", "x", 6, 6.0, 5, 0.10, 1.0) < base       # losa más rígida


def test_auc_mann_whitney():
    assert te.auc(np.array([3.0, 4.0]), np.array([1.0, 2.0])) == 1.0
    assert te.auc(np.array([1.0]), np.array([1.0])) == 0.5


def test_heldout_es_nuevo():
    # El held-out cambia el espesor de muro y el factor de rigidez de losa, nunca vistos en HE5b ni HE5b2.
    assert set(te.HELDOUT_E["TW"]).isdisjoint({0.20})
    assert set(te.HELDOUT_E["FE"]).isdisjoint({0.25, 0.5, 1.0})
    n = math.prod(len(v) for v in te.HELDOUT_E.values()) * 2 * 3
    assert n == 864
