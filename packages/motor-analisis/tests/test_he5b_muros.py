"""Pruebas de cálculo a mano del modelo de muros de #607 (columna ancha con brazos rígidos)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "validacion"))

from src.portico3d import Caso3D, Elemento3D, Nodo3D, Portico3D  # noqa: E402
import he5b_muros_607 as hm  # noqa: E402
from he6_qi_deriva import EC, GC, H  # noqa: E402


def test_inercia_del_muro_a_mano():
    # L = 6 m, tw = 0,20 m: Ig = 0,20·6³/12 = 3,6 m⁴; 0,70·Ig = 2,52 m⁴ (resiste X en un muro en X)
    A, Iy, Iz, J, Ip = hm.prop_muro("x", 6.0, 3, corte=False)
    assert A == pytest.approx(1.2)
    assert Iz == pytest.approx(2.52) and Ip == pytest.approx(2.52)
    assert Iy == pytest.approx(0.70 * 6.0 * 0.2**3 / 12)
    # muro en Y: se intercambian
    _, Iy2, Iz2, _, _ = hm.prop_muro("y", 6.0, 3, corte=False)
    assert Iy2 == pytest.approx(2.52) and Iz2 == pytest.approx(Iy)


def test_correccion_por_cortante_a_mano():
    # H total = 9 m: I_ef = I / (1 + 3·E·I·1,2 / (G·A·H²)); con G = E/2,4: 1 + 3·2,52·1,2·2,4/(1,2·81) = 1,224
    _, _, Iz, _, _ = hm.prop_muro("x", 6.0, 3, corte=True)
    assert Iz == pytest.approx(2.52 / (1 + 3 * 2.52 * 1.2 * 2.4 / (1.2 * 81)), rel=1e-9)
    assert Iz == pytest.approx(2.52 / 1.224, rel=1e-3)


def test_columna_ancha_con_brazos_es_un_voladizo():
    """Muro de 6 m, un piso de 3 m, fuerza P = 100 kN en X en el extremo de un brazo: δ = P·H³/(3·E·I).
    Los brazos son 10 veces más rígidos que el muro: el error debe quedar por debajo del 1 %."""
    A, Iy, Iz, J, Ip = hm.prop_muro("x", 6.0, 1, corte=False)
    nodos = [Nodo3D(3, 0, 0), Nodo3D(3, 0, H), Nodo3D(0, 0, H), Nodo3D(6, 0, H)]
    br = dict(E=EC, G=GC, A=10 * A, Iy=10 * Ip, Iz=10 * Ip, J=10 * Ip)
    els = [Elemento3D(0, 1, EC, GC, A, Iy, Iz, J), Elemento3D(1, 2, **br), Elemento3D(1, 3, **br)]
    m = Portico3D(nodos, els, {0: (True,) * 6})
    r = m.resolver(Caso3D("P", nodales={2: (100.0, 0, 0, 0, 0, 0)}))
    esperado = 100.0 * H**3 / (3 * EC * Ip)
    assert r.u[1, 0] == pytest.approx(esperado, rel=0.01)
    assert r.u[3, 0] == pytest.approx(esperado, rel=0.01)       # el brazo arrastra el otro extremo igual


def test_disposiciones_de_muros():
    xs, ys = [0, 6, 12, 18], [0, 6, 12, 18, 24]        # NY = 4
    ext = hm.muros_de("extremos", xs, ys)
    assert sum(d == "x" for d, *_ in ext) == 2 and sum(d == "y" for d, *_ in ext) == 2
    assert ext[1] == ("x", (6, 24), (12, 24))
    assert ext[2] == ("y", (0.0, 6), (0.0, 12))           # vano j = (5 − 2)//2 = 1
    assert len(hm.muros_de("extremos_centro", xs, ys)) == 5
    assert hm.muros_de("extremos_centro", xs, ys)[4] == ("x", (6, 12), (12, 12))
    nuc = hm.muros_de("nucleo", xs, ys)
    assert {(d, a, b) for d, a, b in nuc} == {("x", (6, 6), (12, 6)), ("x", (6, 12), (12, 12)),
                                               ("y", (6, 6), (6, 12)), ("y", (12, 6), (12, 12))}


def test_losa_muy_rigida_reproduce_el_rigido_con_muros():
    """Con E_losa enorme el semirrígido debe converger al rígido también con muros (control del ensamblaje)."""
    gp = hm._geopot()
    f = hm.evaluar(gp, "portico_muros", "extremos", 3, 6.0, 3, 0.15, 1e4)
    assert f["error_max"] < 0.01


def test_familia_de_dominios_fijada():
    ds = list(hm.dominios_candidatos())
    assert len(ds) == 3 * 3 * 3 * 5
    assert {"aspecto_max": 2.0, "t_min": 0.10, "N_max": 6, "disposiciones": ["nucleo"]} in ds
