"""Pruebas de cálculo a mano de HE5b2 (#607): métrica normalizada y malla fina 2×2."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "validacion"))

import he5b2_muros_607 as h2  # noqa: E402


def test_cortante_normalizado_a_mano():
    # muro con 100 kN (rígido) y 103 kN (semi) en un piso, otro con 0,5 y 2,5: máx |Δ| = 3; V_basal = 1000 → 0,003
    vr = {(1, "a"): 100.0, (1, "b"): 0.5}
    vs = {(1, "a"): 103.0, (1, "b"): 2.5}
    assert h2.err_cortante_norm(vr, vs, 1000.0) == pytest.approx(0.003)


def test_deriva_normalizada_no_la_domina_un_piso_diminuto():
    # piso 1: 0,166 → 0,175 mm (5,4 % con la métrica vieja); piso 3: 2,0 → 2,05 mm; máx del edificio 2,0
    dr = {(1, "c"): 0.166, (2, "c"): 1.2, (3, "c"): 2.0}
    ds = {(1, "c"): 0.175, (2, "c"): 1.21, (3, "c"): 2.05}
    assert h2.err_deriva_norm(dr, ds) == pytest.approx(0.05 / 2.0)
    assert h2.hm._err_deriva(dr, ds) == pytest.approx(0.009 / 0.166)


def test_cargas_finas_suman_la_fuerza_del_piso():
    modf = h2.modelo_fino("muros", "extremos", 2, 6.0, 4, 0.10, 0.5)
    *_, finos, xf, yf = modf
    nod = h2.cargas_finas(finos, xf, yf, [400.0, 600.0], 0)
    assert sum(v[0] for v in nod.values()) == pytest.approx(1000.0)
    # 7 × 9 puntos de malla por piso, incluidos los 4 nodos de muro en medio borde
    assert all(len(m) == 7 * 9 for m in finos)


def test_losa_fina_muy_rigida_reproduce_el_rigido():
    gp = h2.hm._geopot()
    f = h2.evaluar(gp, "portico_muros", "extremos", 3, 6.0, 3, 0.15, 1e4, fino=True)
    assert f["error_max"] < 0.01


def test_heldout_nuevo_es_disjunto():
    b, v = h2.hm.BUSQUEDA, h2.hm.HELDOUT
    for k in ("N", "L", "t"):
        assert not set(h2.HELDOUT2[k]) & set(b[k])
        assert not set(h2.HELDOUT2[k]) & set(v[k])
    assert len(h2.hm.malla(h2.HELDOUT2)) == 2 * 3 * 3 * 4 * 5 * 3
    assert h2.ALFA_HOLM == pytest.approx(0.0017241, rel=1e-4)
