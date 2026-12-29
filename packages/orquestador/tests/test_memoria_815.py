"""#815: la memoria del edificio no puede decir CUMPLE si el informe declara fallas. Caso reproducido en la auditoría."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import diseno_edificio_3d as de  # noqa: E402


@pytest.mark.parametrize("columnas, estado", [((250, 750), "NO CUMPLE"), ((300, 750), "CUMPLE")])
def test_la_memoria_y_el_informe_dicen_lo_mismo(columnas, estado):
    inf = de.disenar_edificio(de.ProyectoEdificio3D(
        luces_x_m=(5.0, 5.0), luces_y_m=(5.0, 5.0), alturas_piso_m=(3.0, 3.0), columnas_mm=columnas,
        vigas_mm=((350, 550), (350, 550)), carga_muerta_kpa=6.0, carga_viva_kpa=1.8, aa=0.10, av=0.10, perfil_suelo="D",
        capacidad="DMI", divipola="08001"))
    assert inf.cumple is (estado == "CUMPLE") and inf.memoria.fallas_diseno == inf.fallas
    assert inf.memoria.estado == estado and json.loads(inf.memoria.a_json())["cumple"] is inf.cumple
    assert estado in inf.memoria.a_html()
