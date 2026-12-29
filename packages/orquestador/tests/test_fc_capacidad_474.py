"""C.21.1.4.2 (#474) en el orquestador: con capacidad DMO o DES, f'c < 21 MPa se rechaza antes de diseñar.

La calidad "2500" (17,5 MPa) de FC_MPA_POR_CALIDAD queda fuera en DMO/DES ("2000" ya la rechaza C.1.1.1, #480); en DMI o sin
capacidad (modo gravitacional del diseño inverso) no cambia nada.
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
NORMA = r"C\.21\.1\.4\.2"


@pytest.mark.parametrize("cap", ["DMO", "DES"])
@pytest.mark.parametrize("cal", ["2500"])   # "2000" ya cae antes por C.1.1.1 (#480)
def test_portico_rechaza_calidades_bajo_21_mpa(cap, cal):
    p = dp.ProyectoPortico(**PORTICO, capacidad=cap, calidad_concreto=cal)
    for f in (dp.diseno_portico, di.diseno_integral, dpp.diseno_por_pisos):
        with pytest.raises(ValueError, match=NORMA):
            f(p)


def test_pareto_rechaza_si_alguna_calidad_baja_de_21_mpa_en_des():
    with pytest.raises(ValueError, match=NORMA):
        op.optimizar_portico(dp.ProyectoPortico(**PORTICO, capacidad="DES"), calidades=("2500", "3000"))


def test_municipio_de_zona_alta_tambien_rechaza():
    # Pereira: zona alta → DES por la cascada A-4, sin capacidad explícita
    with pytest.raises(ValueError, match=NORMA):
        dp.diseno_portico(dp.ProyectoPortico(**PORTICO, municipio="Pereira", calidad_concreto="2500"))


@pytest.mark.parametrize("cal", ["2500"])   # "2000" ya cae antes por C.1.1.1 (#480)
def test_diseno_inverso_rechaza_en_des_y_no_cambia_sin_capacidad(cal):
    with pytest.raises(ValueError, match=NORMA):
        dinv.diseno_inverso(dinv.ProyectoViga(luz_m=5.0, carga_muerta_kn_m=15.0, carga_viva_kn_m=8.0, capacidad="DES"),
                            calidades=(cal,))
    # Sin municipio ni capacidad: modo gravitacional, C.21 no aplica
    inf = dinv.diseno_inverso(dinv.ProyectoViga(luz_m=5.0, carga_muerta_kn_m=15.0, carga_viva_kn_m=8.0), calidades=("2500",))
    assert inf.optimo_global is not None


@pytest.mark.parametrize("cap", ["DMO", "DES"])
def test_edificio_3d_rechaza_fc_17_5(cap):
    a = 0.25 if cap == "DES" else 0.20
    with pytest.raises(ValueError, match=NORMA):
        de.ProyectoEdificio3D(luces_x_m=(6.0,), luces_y_m=(5.0,), alturas_piso_m=(3.0,), columnas_mm=(500,),
                              vigas_mm=((300, 500),), carga_muerta_kpa=6.0, carga_viva_kpa=1.8, aa=a, av=a,
                              perfil_suelo="D", capacidad=cap, fc_mpa=17.5)


def test_edificio_3d_dmi_con_17_5_se_admite():
    de.ProyectoEdificio3D(luces_x_m=(6.0,), luces_y_m=(5.0,), alturas_piso_m=(3.0,), columnas_mm=(500,),
                          vigas_mm=((300, 500),), carga_muerta_kpa=6.0, carga_viva_kpa=1.8, aa=0.05, av=0.05,
                          perfil_suelo="D", capacidad="DMI", fc_mpa=17.5)
