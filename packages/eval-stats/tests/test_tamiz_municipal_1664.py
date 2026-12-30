"""#1664: el control por pendiente con faltantes o sin variación daba una correlación nan que seguía hasta la tabla."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "investigacion"))

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from tamiz_municipal import limites, rho  # noqa: E402

RG = np.random.default_rng(3)
N = 60
G = np.repeat(np.arange(6), 10)
C = RG.normal(size=N)
D = {"x": C + RG.normal(size=N), "y": C + RG.normal(size=N), "c": C, "fijo": G.astype(float)}
TODO = np.arange(N)


def test_un_faltante_en_el_control_quita_solo_esa_fila():
    d = {**D, "c": np.where(TODO == 7, np.nan, C)}
    r = rho(d, "x", "y", TODO, G, "c")
    otra = np.delete(TODO, 7)
    assert r[2] == N - 1 and r == pytest.approx(rho(D, "x", "y", otra, G[otra], "c"))


def test_control_constante_en_cada_departamento_no_es_evaluable():
    r = rho(D, "x", "y", TODO, G, "fijo")
    assert np.isnan(r[0]) and np.isnan(r[1]) and r[2] == N


def test_grupos_de_uno_no_son_evaluables():
    assert np.isnan(rho(D, "x", "y", TODO[:6], np.arange(6))[0])


def test_sin_faltantes_da_la_correlacion_parcial_de_siempre():
    r_xy, r_xc, r_yc = (rho(D, a, b, TODO, G)[0] for a, b in (("x", "y"), ("x", "c"), ("y", "c")))
    assert rho(D, "x", "y", TODO, G, "c")[0] == pytest.approx((r_xy - r_xc * r_yc) / np.sqrt((1 - r_xc ** 2) * (1 - r_yc ** 2)))
    assert rho(D, "x", "x", TODO, G)[:2] == (1.0, 0.0)


def test_limites_cuenta_las_replicas_perdidas():
    lo, hi, malas = limites([0.1, np.nan, 0.3])
    assert malas == 1 and 0.1 <= lo < hi <= 0.3 and np.isnan(limites([np.nan])[0])
