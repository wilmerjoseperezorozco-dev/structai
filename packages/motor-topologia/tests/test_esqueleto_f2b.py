"""F2b de #1203: de densidades a cercha (Zhang-Suen, grafo, análisis y verificación C-A).

Dibujo sintético en una malla de 90 × 30 (dominio 3,0 × 1,0 m, píxel de 1/30 m): arco atirantado con barras de 5
píxeles de grosor entre A = (0,15; 0,15), B = (2,85; 0,15) y C = (1,50; 0,85). El esqueleto debe dar 3 nodos y
3 barras, cerca de esos puntos.

A mano con la geometría extraída (A', B', C'): con P vertical en C', simetría aproximada,
  T = reacción · Δx/Δz con reacción = P·(xB − xC)/(xB − xA) en A' (cercha isostática, equilibrio de nudos).
Con la geometría dibujada: Δx = 1,35, Δz = 0,70, T = 500·1,35/0,70 = 964,3 kN para P = 1 000 kN.

La prueba con SIMP (viga simplemente apoyada 90 × 30, Vf = 0,3, filtro de densidad, 300 iteraciones) comprueba que la
OT da el mismo arco atirantado para umbrales 0,3, 0,5 y 0,7.
"""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.esqueleto import (binarizar, cercha_desde_densidades, grafo_del_esqueleto, zhang_suen)  # noqa: E402
from src.puntal_tensor import Apoyo  # noqa: E402

NX, NZ, L, H = 90, 30, 3.0, 1.0
A, B, C = (0.15, 0.15), (2.85, 0.15), (1.50, 0.85)


def _dibujar(segmentos, grosor_px=2.5):
    j, i = np.meshgrid(np.arange(NX), np.arange(NZ))
    x, z = (j + 0.5) * L / NX, (NZ - i - 0.5) * H / NZ
    img = np.zeros((NZ, NX))
    for (x1, z1), (x2, z2) in segmentos:
        dx, dz = x2 - x1, z2 - z1
        t = np.clip(((x - x1) * dx + (z - z1) * dz) / (dx * dx + dz * dz), 0, 1)
        dist = np.hypot(x - (x1 + t * dx), z - (z1 + t * dz))
        img[dist <= grosor_px * L / NX] = 1.0
    return img


ARCO = _dibujar([(A, C), (C, B), (A, B)])
APOYOS = {A: Apoyo("fijo", 200), B: Apoyo("rodillo", 200)}


def test_zhang_suen_adelgaza_una_franja_a_un_pixel():
    img = np.zeros((11, 40), bool)
    img[3:8, 2:38] = True
    sk = zhang_suen(img)
    assert sk[:, 10:30].sum(axis=0).tolist() == [1] * 20      # una sola fila en el tramo central


def test_binarizar_valida_umbral():
    assert binarizar(np.array([[0.4, 0.6]])).tolist() == [[False, True]]
    with pytest.raises(ValueError):
        binarizar(np.zeros((2, 2)), 1.0)


def test_arco_sintetico_da_tres_nodos_y_las_fuerzas_a_mano():
    r = cercha_desde_densidades(ARCO, L, H, {C: (0.0, -1000.0)}, APOYOS, 400, 28, 250)
    assert len(r.grafo.nodos) == 3 and len(r.grafo.aristas) == 3
    for p in (A, B, C):
        assert min(math.dist(p, q) for q in r.grafo.nodos.values()) < 0.1
    v = r.verificacion
    tipos = sorted(f.tipo for f in v.fuerzas)
    assert tipos == ["puntal", "puntal", "tensor"]
    n = r.grafo.nodos
    xa, xb = sorted([n[k][0] for k in n if n[k][1] < 0.5])
    za = min(q[1] for q in n.values())
    xc, zc = max(n.values(), key=lambda q: q[1])
    tensor = [f for f in v.fuerzas if f.tipo == "tensor"][0]
    ra = 1000 * (xb - xc) / (xb - xa)
    # el tensor no es exactamente horizontal si los nodos inferiores difieren en z: se compara con tolerancia de 2 %
    assert tensor.fuerza_kn == pytest.approx(ra * (xc - xa) / (zc - za), rel=0.02)
    assert tensor.fuerza_kn == pytest.approx(964.3, rel=0.05)
    assert r.acero_requerido_cm3 == pytest.approx(tensor.fuerza_kn * 1e3 / (0.75 * 420) * tensor.longitud_m, rel=1e-9)


def test_colgante_baja_el_nodo_y_el_angulo_c_a_2_5_bloquea():
    # el colgante C–(1,5; 0,15) es isostático (5 barras + 3 reacciones = 2·4 nodos), pero la bifurcación baja el nodo
    # superior a z ≈ 0,78 y el ángulo puntal–tensor en el apoyo queda en ≈ 24° < 25°: abstención, no «cumple»
    img = _dibujar([(A, C), (C, B), (A, B), (C, (1.50, 0.15))])
    r = cercha_desde_densidades(img, L, H, {C: (0.0, -1000.0)}, APOYOS, 400, 28, 250)
    assert len(r.grafo.nodos) == 4 and len(r.grafo.aristas) == 5
    assert r.estado == "ABSTENCION" and "C-A.2.5" in r.motivo_abstencion


def test_carga_lejos_del_material_se_abstiene():
    r = cercha_desde_densidades(ARCO, L, H, {(1.5, 0.3): (0.0, -1000.0)}, APOYOS, 400, 28, 250,
                                tolerancia_ubicacion_m=0.05)
    assert r.estado == "ABSTENCION" and "esqueleto" in r.motivo_abstencion


def test_cercha_hiperestatica_se_abstiene():
    # dos diagonales cruzadas en un rectángulo: más barras que ecuaciones
    p1, p2, p3, p4 = (0.15, 0.15), (2.85, 0.15), (2.85, 0.85), (0.15, 0.85)
    img = _dibujar([(p1, p2), (p2, p3), (p3, p4), (p4, p1), (p1, p3), (p2, p4)])
    r = cercha_desde_densidades(img, L, H, {p4: (0.0, -500.0), p3: (0.0, -500.0)},
                                {p1: Apoyo("fijo", 200), p2: Apoyo("rodillo", 200)}, 400, 28, 250)
    assert r.estado == "ABSTENCION" and "isostática" in r.motivo_abstencion


def test_grafo_vacio():
    sk = np.zeros((5, 5), bool)
    assert grafo_del_esqueleto(sk, 0.1, 0.1, 0.2).nodos == {}


@pytest.mark.parametrize("umbral", [0.3, 0.5, 0.7])
def test_simp_viga_simple_da_arco_atirantado(umbral, densidades_viga_simple):
    r = cercha_desde_densidades(densidades_viga_simple, L, H, {(1.5, 1.0): (0.0, -1000.0)},
                                {(0.0, 0.0): Apoyo("fijo", 300), (3.0, 0.0): Apoyo("rodillo", 300)}, 400, 28, 300,
                                umbral=umbral)
    assert r.estado == "VERIFICADO" and len(r.grafo.nodos) == 3 and len(r.grafo.aristas) == 3
    tensor = [f for f in r.verificacion.fuerzas if f.tipo == "tensor"][0]
    assert 800 < tensor.fuerza_kn < 950


@pytest.fixture(scope="module")
def densidades_viga_simple():
    from src.simp import Problema, optimizar
    nodo = lambda ix, iy: ix * (NZ + 1) + iy          # noqa: E731
    izq, der = nodo(0, NZ), nodo(NX, NZ)
    p = Problema(NX, NZ, 0.3, 3.0, 0.04 * NX, "densidad", ((2 * nodo(NX // 2, 0) + 1, -1.0),),
                 (2 * izq, 2 * izq + 1, 2 * der + 1), max_iteraciones=300)
    return optimizar(p).densidades
