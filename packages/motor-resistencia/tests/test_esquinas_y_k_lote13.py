"""#1239: esfuerzos solo donde hay material y K arriostrado contra apoyos desplazables."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest

from src.flexion import resolver
from src.schemas import SolicitudFlexionSeccion
from src.schemas_f3 import SolicitudPandeo


def _r(b, h, x, y, hueco): return dict(b_mm=b, h_mm=h, x_mm=x, y_mm=y, hueco=hueco)


def test_hueco_en_la_esquina_no_reporta_esfuerzo_donde_no_hay_material():
    v = resolver(SolicitudFlexionSeccion(rectangulos=[_r(100, 100, 0, 0, False), _r(50, 50, 25, 25, True)],
                                                mx_knm=1.0, my_knm=1.0, n_kn=0.0, vy_kn=0.0))
    puntos = {(e.x_mm, e.y_mm): e.sigma_mpa for e in v.esfuerzos_esquinas}
    assert (50.0, 50.0) not in puntos and {(0.0, 0.0), (50.0, 0.0), (0.0, 50.0)} <= set(puntos)
    # a mano: I = 5,7292e6 e Ixy = -2,0833e6 mm4, centroide en (-8,333; -8,333): s = -1e6·(x + y + 16,667)/(I + Ixy)
    assert puntos[(0.0, 0.0)] == pytest.approx(-4.5714, abs=1e-3)
    assert v.sigma_min_mpa == min(puntos.values()) == pytest.approx(-18.2857, abs=1e-3)      # antes -32,0 en (50, 50), sin material


_P = dict(e_mpa=200000.0, area_mm2=5000.0, inercia_mm4=2.0e7, longitud_m=3.0, fy_mpa=250.0, criterio_k="nsr10_arriostrado")


@pytest.mark.parametrize("apoyos", ["empotrado_libre", "empotrado_guiado", "articulado_guiado"])
def test_k_arriostrado_rechaza_apoyos_que_se_desplazan(apoyos):
    with pytest.raises(ValueError, match="desplaza"):
        SolicitudPandeo(**_P, apoyos=apoyos)


def test_k_arriostrado_admite_apoyos_sin_desplazamiento():
    SolicitudPandeo(**_P, apoyos="articulado_articulado")
