"""C.1.1.1 (#480): la calidad "2000" (14 MPa) queda por debajo del mínimo del concreto estructural (17 MPa) y se rechaza
en todos los flujos de diseño, con cualquier capacidad o sin ella. Las calidades "2500" a "4000" no cambian.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_edificio_3d as de
from src import diseno_integral as di
from src import diseno_inverso as dinv
from src import diseno_por_pisos as dpp
from src import diseno_portico as dp
from src import optimizador_pareto as op

PORTICO = dict(luces_m=(5.0, 5.0), alturas_piso_m=(3.0, 3.0), carga_muerta_kn_m=20.0, carga_viva_kn_m=6.0,
               fuerzas_laterales_kn=(40.0, 70.0))
NORMA = r"C\.1\.1\.1"


@pytest.mark.parametrize("cap", ["DMI", "DMO", "DES"])
def test_portico_rechaza_2000_con_cualquier_capacidad_c_1_1_1(cap):
    p = dp.ProyectoPortico(**PORTICO, capacidad=cap, calidad_concreto="2000")
    for f in (dp.diseno_portico, di.diseno_integral, dpp.diseno_por_pisos):
        with pytest.raises(ValueError, match=NORMA):
            f(p)


def test_pareto_rechaza_2000_c_1_1_1():
    with pytest.raises(ValueError, match=NORMA):
        op.optimizar_portico(dp.ProyectoPortico(**PORTICO, capacidad="DMI"), calidades=("2000", "3000"))


def test_diseno_inverso_rechaza_2000_aun_sin_capacidad_c_1_1_1():
    with pytest.raises(ValueError, match=NORMA):
        dinv.diseno_inverso(dinv.ProyectoViga(luz_m=5.0, carga_muerta_kn_m=15.0, carga_viva_kn_m=8.0), calidades=("2000",))


def test_edificio_3d_rechaza_14_mpa_en_dmi_c_1_1_1():
    with pytest.raises(ValueError, match=NORMA):
        de.ProyectoEdificio3D(luces_x_m=(6.0,), luces_y_m=(5.0,), alturas_piso_m=(3.0,), columnas_mm=(500,),
                              vigas_mm=((300, 500),), carga_muerta_kpa=6.0, carga_viva_kpa=1.8, aa=0.05, av=0.05,
                              perfil_suelo="D", capacidad="DMI", fc_mpa=14.0)


@pytest.mark.parametrize("cal", ["2500", "3000", "4000"])
def test_dmi_con_calidades_de_17_5_o_mas_sigue_disenando(cal):
    inf = dinv.diseno_inverso(dinv.ProyectoViga(luz_m=5.0, carga_muerta_kn_m=15.0, carga_viva_kn_m=8.0), calidades=(cal,))
    assert inf.optimo_global is not None
