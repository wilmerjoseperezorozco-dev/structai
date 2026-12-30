"""Lote 13: recubrimiento del proyecto en el nudo (#1269), signo del sismo en Q (#559) e identidad del municipio (#135)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from types import SimpleNamespace

from src import diseno_edificio_3d as d3
from src import diseno_integral as di
from src import segundo_orden as so
from src.diseno_portico import ProyectoPortico, _capacidad

MAT = di._viga.Materiales(fc=28.0, fy=420.0, fyt=420.0)
VIGA = SimpleNamespace(b=350.0, h=500.0, dia="6", n_sup=5, n_inf=3, estribo_dia="3")


@pytest.mark.parametrize("rec", [20.0, 40.0, 75.0, 100.0])
def test_momentos_nominales_iguales_en_2d_y_3d(rec):
    assert di._mn_viga(VIGA, MAT, rec) == pytest.approx(d3._mn_viga(VIGA, MAT, rec), rel=1e-12)


def test_mas_recubrimiento_baja_el_momento_de_la_viga():
    assert di._mn_viga(VIGA, MAT, 75.0)[0] < di._mn_viga(VIGA, MAT, 40.0)[0]
    assert di.nudos_des(VIGA, 450.0, MAT, 3.0, 3, 40.0) != di.nudos_des(VIGA, 450.0, MAT, 3.0, 3, 75.0)


def test_q_no_depende_del_sentido_del_sismo():
    mas = so.q_entrepisos([1800.0, 800.0], [10.0, 20.0], [0.010, 0.015], [3.0, 3.0])
    menos = so.q_entrepisos([1800.0, 800.0], [-10.0, -20.0], [-0.010, -0.015], [3.0, 3.0])
    assert menos.tolist() == mas.tolist() and mas.min() > 0


def test_codigo_y_municipio_distintos_se_rechazan():
    p = ProyectoPortico(luces_m=(5.0,), alturas_piso_m=(3.0,), carga_muerta_kn_m=20.0, carga_viva_kn_m=6.0, municipio="Pereira",
                        departamento="Risaralda", codigo_dane="08001")
    with pytest.raises(ValueError, match="corrija"):
        _capacidad(p)
