"""#488: los ganchos suplementarios de columna que el diseño supone (una rama por barra del perímetro, C.7.10.5.3) se
cuentan en cantidades y costo. El diseño estructural no cambia."""
import dataclasses
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.cantidades_costo import (_kg, cantidades_columna, longitud_gancho_m, longitud_ganchos_columna_m)
from src.columna import disenar_columna
from src.contrato_elementos import SolicitudColumnaConcreto, columna_contrato
from src.viga import AREA_MM2

from test_columna import M, _dem
from test_contrato_elementos import COLUMNA


def _un_diseno(n_cara):
    d = next(x for x in disenar_columna(500, 500, _dem(P=(1500.0,)), "DMO", M) if x.n_cara == n_cara)
    return d


@pytest.mark.parametrize("n_cara,esperado", [(2, 0), (3, 2), (4, 4), (6, 8)])
def test_ganchos_por_estribo_son_n_menos_2_por_direccion_c_7_10_5_3(n_cara, esperado):
    d = dataclasses.replace(_un_diseno(3), n_cara=n_cara)
    assert d.ganchos_por_estribo == esperado and d.n_ganchos == esperado * d.n_estribos


def test_cantidades_incluyen_el_acero_de_los_ganchos_c_7_10_5_3():
    d = _un_diseno(3)
    sin = dataclasses.replace(d, n_cara=2)                                  # mismo estribo, sin barras intermedias
    largo = (3 - 2) * 2 * longitud_gancho_m(500, 40.0, d.estribo) * d.n_estribos
    assert longitud_ganchos_columna_m(d) == pytest.approx(largo) and longitud_ganchos_columna_m(sin) == 0.0
    q = cantidades_columna(d, 3.0)
    q_sin_ganchos = q.acero_kg - _kg(AREA_MM2[d.estribo], largo)
    assert q.acero_kg > q_sin_ganchos > 0


def test_contrato_reporta_ganchos_y_no_cambia_el_diseno():
    r = columna_contrato(SolicitudColumnaConcreto(**COLUMNA))
    assert r.valor.factible
    for a in r.valor.armados:
        assert a.ganchos_por_estribo == 2 * (a.n_por_cara - 2) and a.n_ganchos == a.ganchos_por_estribo * a.n_estribos
