"""Validación de F0 contra ejemplos publicados (#490, preregistro en el issue). Solo entradas y resultados numéricos, con su
cita; el texto de las fuentes no se copia. Detalle y erratas en validacion/VALIDACION_F0.md."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import familias as f
from src import secciones as s

# Universidad del Valle, «Guía metodológica» de diseño en madera con el Título G de la NSR-10, caso de estudio 5 (carga
# axial), págs. 79–85. Entradas: ℓu = 3000 mm, Ke = 1,5, sección 150 × 150 en la esbeltez, Fc* = 21,82 MPa (22 MPa con
# CD = 1,00, Cm = 0,75, Ct = 1,00, CF = 1,15, Cin = 1,00, Cr = 1,15), E'min = 7130 MPa, c = 0,8.
# Publicado: λ = 30; FCE = 6,51 MPa; Cp = 0,263 (calculado con FCE = 6,15, errata); F'c = 5,73 MPa; Pa = 57 300 N con
# An = 10 000 mm² (sección 100 × 100 de los datos, errata).
FC_EST, E_MIN = 21.82, 7130.0


def test_madera_esbeltez_y_fce_del_caso_univalle_g_4_3():
    r = f.madera(s.rectangular(150, 150), "aserrada", FC_EST, E_MIN, 1.5, 3000)
    assert r.esbeltez == pytest.approx(30.0, rel=1e-9)                     # G.4.3-2: 4500 / 150
    assert 0.822 * E_MIN / r.esbeltez ** 2 == pytest.approx(6.51, abs=0.005)   # Tabla G.4.3-3
    assert 22 * 1.00 * 0.75 * 1.00 * 1.15 * 1.00 * 1.15 == pytest.approx(FC_EST, abs=0.005)
    assert f.C_MADERA["aserrada"] == 0.8


def test_madera_cp_y_pa_reproducen_el_caso_univalle_con_sus_mismos_numeros_g_4_3():
    """Con los números que el ejemplo usa de verdad (FCE = 6,15 en Cp, An = 10 000 mm²): Cp 0,263 y Pa 57,3 kN.
    Criterio preregistrado: |Δ| ≤ 2 %."""
    e_que_da_6_15 = 6.15 * 30 ** 2 / 0.822
    r = f.madera(s.rectangular(150, 150), "aserrada", FC_EST, e_que_da_6_15, 1.5, 3000)
    cp = r.capacidad_kN * 1e3 / (FC_EST * 150 * 150)
    assert cp == pytest.approx(0.263, abs=0.0005)
    assert cp * FC_EST * 10_000 / 1e3 == pytest.approx(57.3, rel=0.02)


def test_madera_caso_univalle_corregido_g_4_3():
    """Con FCE = 6,51, el valor que el propio ejemplo calcula, Cp sube a 0,277: el ejemplo subestima Cp en un 5 %."""
    r = f.madera(s.rectangular(150, 150), "aserrada", FC_EST, E_MIN, 1.5, 3000)
    cp = r.capacidad_kN * 1e3 / (FC_EST * 150 * 150)
    assert cp == pytest.approx(0.2772, abs=0.0005)
    assert cp > 0.263 * 1.04
