"""Hallazgos de Codex en topología (#1203, #1195): caras de carga omitidas, áreas infinitas y cumplimiento del diseño devuelto."""
import dataclasses
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import puntal_tensor as pt  # noqa: E402
from src import puntal_tensor_3d as p3  # noqa: E402
from src import simp  # noqa: E402


def test_la_cara_de_carga_sin_placa_queda_en_pendientes():
    m = pt.viga_alta_carga_concentrada(4, 1500, 300, 100, 300, 300, 150, 28).modelo
    assert not any("cara de carga" in x for x in pt.verificar(m).pendientes)
    r = pt.verificar(dataclasses.replace(m, anchos_carga_mm={}))
    assert any("cara de carga" in x for x in r.pendientes)


@pytest.mark.parametrize("area", [math.inf, math.nan, 0.0, -1.0])
def test_el_modelo_3d_rechaza_areas_que_no_existen(area):
    m = p3.encepado_cuatro_pilotes(3, 3, 1500, 400, 1000, 400, 400, 200, 100, 28).modelo
    with pytest.raises(ValueError, match="finitas y positivas"):
        dataclasses.replace(m, areas_carga_mm2={"C": area})
    sin = p3.verificar_3d(dataclasses.replace(m, areas_carga_mm2={}))
    assert any("Nodo C" in x and "NO se verifica" in x for x in sin.pendientes)


@pytest.mark.parametrize("vueltas", [1, 200])
def test_el_cumplimiento_es_el_de_la_densidad_entregada(vueltas):
    p = simp.Problema(nelx=20, nely=8, fraccion_volumen=0.5, penalizacion=3.0, radio_filtro=2.0, filtro="sensibilidad", cargas=((1, -1.0),),
                      gdl_fijos=tuple(range(0, 18, 2)) + (2 * 21 * 9 - 1,))
    r = simp.optimizar(dataclasses.replace(p, max_iteraciones=vueltas))
    x = np.asarray(r.densidades).T.ravel()
    ke, edof = simp.matriz_rigidez_q4(p.nu), simp._conectividad(p.nelx, p.nely)
    n = 2 * (p.nelx + 1) * (p.nely + 1)
    K = np.zeros((n, n))
    for e, g in enumerate(edof):
        K[np.ix_(g, g)] += (simp.EMIN + x[e] ** p.penalizacion * (simp.E0 - simp.EMIN)) * ke
    f = np.zeros(n)
    for g, v in p.cargas:
        f[g] += v
    lib = np.setdiff1d(np.arange(n), p.gdl_fijos)
    assert r.cumplimiento == pytest.approx(f[lib] @ np.linalg.solve(K[np.ix_(lib, lib)], f[lib]), rel=1e-6)
