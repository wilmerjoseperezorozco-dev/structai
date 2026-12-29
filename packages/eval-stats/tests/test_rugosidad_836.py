"""Rugosidad del relieve con superficies de respuesta conocida: la costa no puede inventar rugosidad (#836)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "satelite"))
from _rugosidad import rugosidad  # noqa: E402


def test_plano_inclinado_no_tiene_rugosidad_ni_junto_al_mar():
    p = np.full((20, 20), 12.0)
    p[:, 12:] = np.nan
    r = rugosidad(p)
    assert np.nanmax(r) < 1e-6
    assert np.isnan(r[:, 12:]).all()
    assert np.isfinite(r[5, 11]) and np.isfinite(r[5, 5])         # 15 de 25 celdas válidas: alcanza justo


def test_con_pocas_celdas_validas_no_se_inventa_un_valor():
    p = np.full((9, 9), np.nan)
    p[4, 4] = 10.0
    assert np.isnan(rugosidad(p)).all()


def test_coincide_con_la_desviacion_calculada_celda_a_celda():
    rng = np.random.default_rng(836)
    p = rng.uniform(0, 45, (30, 25))
    p[rng.random(p.shape) < 0.2] = np.nan
    r = rugosidad(p)
    for i in range(30):
        for j in range(25):
            v = p[max(i - 2, 0):i + 3, max(j - 2, 0):j + 3]
            v = v[np.isfinite(v)]
            if np.isnan(p[i, j]) or v.size < 15:
                assert np.isnan(r[i, j])
            else:
                assert abs(r[i, j] - v.std()) < 1e-6


def test_el_borde_del_raster_no_se_mezcla_con_el_borde_opuesto():
    p = np.zeros((20, 20))
    p[:, -2:] = 40.0
    assert np.nanmax(rugosidad(p)[:, :3]) < 1e-9
