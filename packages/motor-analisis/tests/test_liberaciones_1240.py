"""#1240 F1: liberaciones de extremo y diagramas, contra soluciones cerradas."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.contrato_api import SolicitudPortico, resolver_portico_contrato  # noqa: E402

E, A, I = 2e8, 0.01, 1e-4
EI = E * I


def el(i, j, ri=False, rj=False):
    return dict(i=i, j=j, E=E, A=A, I=I, rotula_i=ri, rotula_j=rj)


def resolver(nodos, elementos, apoyos, nodales=None, uniformes=None, diagramas=True):
    s = SolicitudPortico(nodos=nodos, elementos=elementos, apoyos=apoyos, diagramas=diagramas,
                         casos=[dict(nombre="C", nodales=nodales or {}, uniformes=uniformes or {})])
    return resolver_portico_contrato(s).valor


def test_rotula_central_en_viga_biempotrada_da_dos_voladizos():
    """Biempotrada L = 6 con rótula en el centro y P = 10 en la rótula: cada mitad es un voladizo con P/2;
    M en los empotramientos = (P/2)(L/2) = 15, M = 0 en la rótula, flecha (P/2)a³/(3EI)."""
    v = resolver([(0, 0), (3, 0), (6, 0)], [el(0, 1, rj=True), el(1, 2)], {0: (True, True, True), 2: (True, True, True)},
                 nodales={1: (0, -10, 0)})
    c = v.casos["C"]
    assert c.reacciones["0"][2] == pytest.approx(15) and c.reacciones["2"][2] == pytest.approx(-15)
    d0 = c.diagramas[0]
    assert d0.m_knm[-1] == pytest.approx(0, abs=1e-9) and abs(d0.m_knm[0]) == pytest.approx(15)
    assert c.flecha_max_m == pytest.approx(5 * 3**3 / (3 * EI))
    assert c.equilibrio.cierra


def test_armadura_triangular_biarticulada():
    """Nudos (0,0), (4,0), (2,2), P = 10 hacia abajo en la cúspide: diagonales a 45° con N = −5√2, cordón inferior +5;
    momentos nulos y giros de los tres nudos fuera del sistema."""
    els = [el(0, 2, True, True), el(2, 1, True, True), el(0, 1, True, True)]
    v = resolver([(0, 0), (4, 0), (2, 2)], els, {0: (True, True, False), 1: (False, True, False)}, nodales={2: (0, -10, 0)})
    c = v.casos["C"]
    n = [d.n_kn[0] for d in c.diagramas]
    assert n[0] == pytest.approx(-5 * math.sqrt(2)) and n[1] == pytest.approx(-5 * math.sqrt(2)) and n[2] == pytest.approx(5)
    assert all(abs(m) < 1e-9 for d in c.diagramas for m in d.m_knm)
    assert v.nudos_giro_liberado == [0, 1, 2]


def test_viga_simple_uniforme_puntos_notables_y_deformada():
    w, L = 12.0, 5.0
    v = resolver([(0, 0), (L, 0)], [el(0, 1)], {0: (True, True, False), 1: (False, True, False)}, uniformes={0: w})
    d = v.casos["C"].diagramas[0]
    assert d.momento_max_knm == pytest.approx(w * L**2 / 8) and d.x_momento_max_m == pytest.approx(L / 2)
    assert d.x_cortante_cero_m == [pytest.approx(L / 2)] and d.x_inflexion_m == []
    assert min(d.deformada_m) == pytest.approx(-5 * w * L**4 / (384 * EI))


def test_viga_biempotrada_inflexion_en_0211L():
    w, L = 10.0, 6.0
    v = resolver([(0, 0), (L, 0)], [el(0, 1)], {0: (True, True, True), 1: (True, True, True)}, uniformes={0: w})
    d = v.casos["C"].diagramas[0]
    a = L * (0.5 - 1 / (2 * math.sqrt(3)))
    assert d.x_inflexion_m == [pytest.approx(a), pytest.approx(L - a)]
    assert d.momento_max_knm == pytest.approx(-w * L**2 / 12)                    # en el empotramiento, tracción arriba
    assert min(d.deformada_m) == pytest.approx(-w * L**4 / (384 * EI))


def test_rotula_con_uniforme_reparte_como_viga_propped():
    """Empotrada-articulada por rótula de extremo sobre apoyo que restringe el giro: igual a la empotrada-apoyada,
    M_empotramiento = wL²/8 y reacción del extremo articulado 3wL/8."""
    w, L = 8.0, 4.0
    v = resolver([(0, 0), (L, 0)], [el(0, 1, rj=True)], {0: (True, True, True), 1: (False, True, True)}, uniformes={0: w})
    c = v.casos["C"]
    assert c.reacciones["1"][1] == pytest.approx(3 * w * L / 8) and c.reacciones["1"][2] == pytest.approx(0, abs=1e-9)
    assert abs(c.reacciones["0"][2]) == pytest.approx(w * L**2 / 8)


def test_mecanismos_se_rechazan():
    with pytest.raises(ValueError, match="inestable"):          # pórtico con cuatro rótulas: mecanismo de ladeo
        resolver([(0, 0), (0, 3), (4, 3), (4, 0)], [el(0, 1, True, True), el(1, 2, True, True), el(2, 3, True, True)],
                 {0: (True, True, False), 3: (True, True, False)}, nodales={1: (1, 0, 0)})
    with pytest.raises(ValueError, match="Mecanismo"):
        resolver([(0, 0), (4, 0), (2, 2)], [el(0, 2, True, True), el(2, 1, True, True), el(0, 1, True, True)],
                 {0: (True, True, False), 1: (False, True, False)}, nodales={2: (0, 0, 5)})


def test_sin_rotulas_no_cambia_el_resultado():
    base = dict(nodos=[(0, 0), (0, 3), (4, 3), (4, 0)], apoyos={0: (True, True, True), 3: (True, True, True)})
    v1 = resolver(**base, elementos=[el(0, 1), el(1, 2), el(2, 3)], nodales={1: (10, 0, 0)}, uniformes={1: 5},
                  diagramas=False)
    assert v1.casos["C"].diagramas is None and v1.nudos_giro_liberado == []
