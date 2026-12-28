"""F1 de #1195: el optimizador SIMP reproduce el benchmark publicado de la media viga MBB.

Referencia: Andreassen et al. (2011), Struct. Multidisc. Optim. 43:1–16, Fig. 3 (f = 0,5; p = 3; rmin = 0,04·nelx).
Criterio preregistrado en docs/investigacion/TOPOLOGIA_PUNTAL_TENSOR_F0_2026-12.md §4: error relativo ≤ 1 %.
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import Problema, matriz_rigidez_q4, media_viga_mbb, optimizar  # noqa: E402

TOL = 0.01


@pytest.mark.parametrize("filtro,referencia", [("sensibilidad", 216.81), ("densidad", 233.71)])
def test_mbb_60x20_reproduce_la_fig3(filtro, referencia):
    r = optimizar(media_viga_mbb(60, 20, radio_filtro=2.4, filtro=filtro))
    assert r.convergio
    assert abs(r.cumplimiento / referencia - 1) <= TOL
    assert r.fraccion_volumen_final == pytest.approx(0.5, abs=1e-3)
    assert r.densidades.shape == (20, 60)
    assert r.densidades.min() >= 0.0 and r.densidades.max() <= 1.0


@pytest.mark.parametrize("filtro,referencia", [("sensibilidad", 219.52), ("densidad", 235.73)])
def test_mbb_150x50_reproduce_la_fig3(filtro, referencia):
    r = optimizar(media_viga_mbb(150, 50, radio_filtro=6.0, filtro=filtro))
    assert r.convergio
    assert abs(r.cumplimiento / referencia - 1) <= TOL


def test_topologia_con_material_en_la_carga_y_el_apoyo():
    """La forma de la Fig. 3: material sólido bajo la carga (arriba a la izquierda) y sobre el apoyo
    (abajo a la derecha), y huecos en el alma."""
    d = optimizar(media_viga_mbb(60, 20, radio_filtro=2.4)).densidades
    assert d[0, 0] > 0.9 and d[-1, -1] > 0.9
    assert (d < 0.1).mean() > 0.3


def test_cumplimiento_no_crece_al_final():
    h = optimizar(media_viga_mbb(60, 20, radio_filtro=2.4)).historial_cumplimiento
    assert h[-1] < h[0]
    assert h[-1] <= min(h[-10:]) * 1.01


def test_matriz_q4_simetrica_y_con_modos_rigidos():
    ke = matriz_rigidez_q4(0.3)
    assert np.allclose(ke, ke.T)
    tras_x = np.tile([1.0, 0.0], 4)
    tras_y = np.tile([0.0, 1.0], 4)
    coords = np.array([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)])
    rot = np.ravel([(-y, x) for x, y in coords])
    for modo in (tras_x, tras_y, rot):
        assert np.allclose(ke @ modo, 0.0, atol=1e-12)
    autovalores = np.linalg.eigvalsh(ke)
    assert (np.abs(autovalores) < 1e-10).sum() == 3 and autovalores.min() > -1e-10


@pytest.mark.parametrize("cambio,mensaje", [
    (dict(fraccion_volumen=1.0), "fraccion_volumen"),
    (dict(fraccion_volumen=float("nan")), "fraccion_volumen"),
    (dict(radio_filtro=1.0), "radio_filtro"),
    (dict(penalizacion=0.5), "penalizacion"),
    (dict(filtro="otro"), "filtro"),
    (dict(nelx=0), "nelx"),
    (dict(cargas=()), "cargas"),
    (dict(cargas=((1, -1.0),), gdl_fijos=(1,)), "fijo"),
])
def test_entradas_invalidas_se_rechazan(cambio, mensaje):
    base = dict(nelx=6, nely=2, fraccion_volumen=0.5, penalizacion=3.0, radio_filtro=1.5, filtro="sensibilidad",
                cargas=((1, -1.0),), gdl_fijos=(0, 2, 4, 27))
    base.update(cambio)
    with pytest.raises(ValueError, match=mensaje):
        Problema(**base)


def test_sin_convergencia_se_declara():
    r = optimizar(Problema(nelx=30, nely=10, fraccion_volumen=0.5, penalizacion=3.0, radio_filtro=1.5,
                           filtro="sensibilidad", cargas=((1, -1.0),),
                           gdl_fijos=tuple(sorted({2 * i for i in range(11)} | {2 * (31 * 11 - 1) + 1})),
                           max_iteraciones=3))
    assert r.iteraciones == 3 and not r.convergio and r.cambio_final > 0.01
