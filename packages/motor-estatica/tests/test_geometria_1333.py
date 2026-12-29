"""#1333: polígonos simples, huecos dentro de los sólidos y partes sin traslape."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import SolicitudSeccion, seccion_contrato


def rect(x, y, b, h, hueco=False):
    return dict(forma="rectangulo", centro=dict(x=x, y=y), b_m=b, h_m=h, hueco=hueco)


def circ(x, y, r, hueco=False):
    return dict(forma="circulo", centro=dict(x=x, y=y), radio_m=r, hueco=hueco)


def pol(*v, hueco=False):
    return dict(forma="poligono", vertices=[dict(x=a, y=b) for a, b in v], hueco=hueco)


def sec(*partes):
    return seccion_contrato(SolicitudSeccion(partes=list(partes))).valor


CUADRADO = rect(0, 0, 10, 10)


@pytest.mark.parametrize("hueco", [circ(5.5, 0, 0.5, True),              # el del issue: fuera, tangente al borde
                                   circ(5, 0, 0.5, True), circ(20, 0, 0.5, True), circ(4.6, 4.6, 0.41, True),
                                   rect(0, 0, 11, 1, True), pol((4, 4), (6, 4), (4, 6), hueco=True)])
def test_hueco_fuera_se_rechaza(hueco):
    with pytest.raises(ValueError, match="sale de la parte sólida"):
        sec(CUADRADO, hueco)


def test_huecos_validos_incluso_tangentes():
    v = sec(CUADRADO, circ(4.5, 0, 0.5, True), circ(3.5, 0, 0.5, True), rect(-4.5, -4.5, 1, 1, True))
    assert v.area_m2 == pytest.approx(100 - 2 * math.pi / 4 - 1)
    # hueco que atraviesa la junta de dos rectángulos en contacto: ningún sólido lo contiene solo
    assert sec(rect(0, 0, 4, 2), rect(0, 2, 4, 2), circ(0, 1, 0.5, True)).area_m2 == pytest.approx(16 - math.pi / 4)


@pytest.mark.parametrize("a,b", [(rect(0, 0, 4, 1), rect(0, 0, 1, 4)), (rect(0, 0, 2, 2), circ(1.2, 0, 0.5)),
                                 (pol((0, 0), (10, 0.1), (0, 0.2)), pol((5, -5), (5.1, 5), (4.9, 5))),
                                 (rect(0, 0, 2, 2), rect(1.999, 0, 2, 2))])
def test_solidos_superpuestos_se_rechazan(a, b):
    """En cruz ningún vértice queda dentro del otro: comprobar solo vértices no lo detectaría."""
    with pytest.raises(ValueError, match="se superponen"):
        sec(a, b)


def test_huecos_superpuestos_se_rechazan():
    with pytest.raises(ValueError, match="huecos.*se superponen"):
        sec(CUADRADO, circ(0, 0, 1, True), circ(1.5, 0, 1, True))


@pytest.mark.parametrize("v", [((0, 0), (2, 2), (2, 0), (0, 2)),                       # corbatín
                               ((0, 0), (4, 0), (4, 4), (2, 0), (0, 4)),               # un vértice toca otra arista
                               ((0, 0), (0, 0), (1, 0), (0, 1)), ((0, 0), (4, 0), (2, 0), (2, 3))])
def test_poligono_no_simple_se_rechaza(v):
    with pytest.raises(ValueError, match="Parte 0: el polígono"):
        sec(pol(*v))


def test_no_depende_del_sentido_ni_de_traslacion_rotacion_o_escala():
    u = [(0, 0), (6, 0), (6, 1), (1, 1), (1, 5), (0, 5)]                               # perfil en L
    base = sec(pol(*u))
    assert sec(pol(*u[::-1])).ix_m4 == pytest.approx(base.ix_m4)
    for ang, dx, k in ((0.3, 100, 1), (1.2, -50, 1e-3), (2.0, 0, 50)):
        c, s = math.cos(ang), math.sin(ang)
        w = [(k * (x * c - y * s) + k * dx, k * (x * s + y * c)) for x, y in u]
        v = sec(pol(*w))
        assert v.area_m2 == pytest.approx(k ** 2 * base.area_m2, rel=1e-7)
        assert v.i1_m4 == pytest.approx(k ** 4 * base.i1_m4, rel=1e-5)
        with pytest.raises(ValueError, match="sale de la parte sólida"):
            sec(pol(*w), circ(k * (3 * c - 3 * s) + k * dx, k * (3 * s + 3 * c), 0.2 * k, True))
