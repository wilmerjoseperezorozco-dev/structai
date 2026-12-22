"""#1355: rectángulos sin traslape y huecos dentro de su material, revisados de forma exacta por celdas."""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import SolicitudFlexionSeccion, flexion_contrato


def sec(*rs, **kw):
    r = [dict(b_mm=b, h_mm=h, x_mm=x, y_mm=y, hueco=u, **({"e_mpa": e[0]} if e else {})) for b, h, x, y, u, *e in rs]
    return flexion_contrato(SolicitudFlexionSeccion(
        rectangulos=r, **{**dict(mx_knm=10, my_knm=0, n_kn=0, vy_kn=10, cortes_y_mm=[]), **kw})).valor


def test_casos_del_issue():
    with pytest.raises(ValueError, match="0 y 1 se superponen"):
        sec((100, 100, 0, 0, False), (100, 100, 0, 50, False))
    with pytest.raises(ValueError, match="hueco 1 sale"):
        sec((100, 100, 0, 0, False), (40, 40, 50, 0, True))


def test_en_cruz_y_huecos_encimados():
    """En cruz ningún vértice de un rectángulo cae dentro del otro."""
    with pytest.raises(ValueError, match="se superponen"):
        sec((200, 20, 0, 0, False), (20, 200, 0, 0, False))
    with pytest.raises(ValueError, match="sale de la parte sólida"):
        sec((100, 100, 0, 0, False), (40, 40, 0, 0, True), (40, 40, 10, 0, True))


def test_contacto_permitido_incluso_con_redondeo():
    """T a mano: ala 200 × 50 sobre alma 50 × 200. Con cotas de 0,1 y 0,2 el borde común no es exacto en coma flotante."""
    v = sec((50, 200, 0, 100, False), (200, 50, 0, 225, False))
    assert v.area_mm2 == 20000 and v.yc_mm == pytest.approx(162.5)
    assert sec((0.3, 0.1, 0, 0.15, False), (0.3, 0.2, 0, 0.3, False)).area_mm2 == pytest.approx(0.09)
    cajon = sec((100, 100, 0, 0, False), (80, 80, 0, 0, True))
    assert cajon.ix_mm4 == pytest.approx((100 ** 4 - 80 ** 4) / 12)


def test_pieza_embebida_de_otro_material():
    """Concreto 300 × 500 (E = 25 000) con una platina de acero 100 × 10 (E = 200 000) dentro, en y = −200. n = 8.
    A transformada = 300·500 + (8 − 1)·1000 = 157 000 mm²."""
    c, a = 25000.0, 200000.0
    v = sec((300, 500, 0, 0, False, c), (100, 10, 0, -200, True, c), (100, 10, 0, -200, False, a))
    assert v.area_mm2 == pytest.approx(157000) and v.yc_mm == pytest.approx(-7000 * 200 / 157000)
    with pytest.raises(ValueError, match="agregue un hueco con el e_mpa"):
        sec((300, 500, 0, 0, False, c), (100, 10, 0, -200, False, a))
    with pytest.raises(ValueError, match="mismo material"):       # el hueco debe quitar concreto, no acero
        sec((300, 500, 0, 0, False, c), (100, 10, 0, -200, True, a))


def test_piezas_separadas_sirven_para_flexion_y_no_para_cortante():
    """Dos platinas de 100 × 10 a ±95 mm: I = 2(100·10³/12 + 1000·95²). Sin alma no hay por dónde pasar el cortante."""
    p = ((100, 10, 0, 95, False), (100, 10, 0, -95, False))
    v = sec(*p, vy_kn=0)
    assert v.ix_mm4 == pytest.approx(2 * (100 * 10 ** 3 / 12 + 1000 * 95 ** 2)) and v.tau_max_mpa == 0
    with pytest.raises(ValueError, match="no tiene material"):
        sec(*p, vy_kn=10)


def test_contra_conteo_en_reticula():
    """300 parejas al azar con coordenadas enteras: se acepta solo si ningún cuadrito de 1 mm queda cubierto dos veces."""
    rng = random.Random(1355)
    vistos = set()
    for _ in range(300):
        rs = [(2 * rng.randint(1, 6), 2 * rng.randint(1, 6), rng.randint(-8, 8), rng.randint(-8, 8), False) for _ in range(2)]
        q = [{(i, j) for i in range(x - b // 2, x + b // 2) for j in range(y - h // 2, y + h // 2)} for b, h, x, y, _ in rs]
        choca = bool(q[0] & q[1])
        vistos.add(choca)
        try:
            v = sec(*rs, vy_kn=0)
            assert not choca and v.area_mm2 == len(q[0] | q[1])
        except ValueError as e:
            assert choca and "se superponen" in str(e), e
    assert vistos == {True, False}
