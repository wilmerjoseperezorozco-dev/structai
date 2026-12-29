"""Forma desplazada del edificio 3D (#210): coincide con la deriva verificada y con el equilibrio de un caso simétrico."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src import contrato_edificio_3d as ce  # noqa: E402

BASE = dict(luces_x_m=[6.0, 6.0], luces_y_m=[6.0, 6.0], alturas_piso_m=[3.5, 3.0, 3.0], columnas_mm=[500.0] * 3,
            vigas_mm=[[350.0, 500.0]] * 3, carga_muerta_kpa=6.0, carga_viva_kpa=1.8, aa=0.10, av=0.10, perfil_suelo="D",
            capacidad="DMI")


@pytest.fixture(scope="module")
def valor():
    return ce.disenar_edificio_3d_contrato(ce.SolicitudDisenoEdificio3D(**BASE)).valor


def test_base_quieta_y_un_nivel_por_piso(valor):
    for d in ("x", "y"):
        niveles = getattr(valor.desplazamientos.casos, d)
        assert len(niveles) == 4
        assert niveles[0].model_dump() == dict(ux=0.0, uy=0.0, rz=0.0, dux=0.0, duy=0.0)


def test_planta_simetrica_mueve_igual_en_las_dos_direcciones(valor):
    c = valor.desplazamientos.casos
    for a, b in zip(c.x[1:], c.y[1:]):
        assert a.ux == pytest.approx(b.uy, rel=1e-6) and a.ux > 0
        assert a.dux == pytest.approx(b.duy, rel=1e-6) and a.dux > 0   # la pendiente lleva el signo del desplazamiento
        assert a.uy == pytest.approx(0.0, abs=1e-6)


def test_la_deriva_del_centro_no_supera_la_verificada(valor):
    """La verificada mide las esquinas (A.6.3.1), envuelve ±e y lleva el 0,7 de secciones fisuradas (A.6.4.1.1): con ese
    mismo 0,7, la del centro de masa queda por debajo, y por encima de la mitad."""
    niveles = valor.desplazamientos.casos.x
    for i, (h, piso) in enumerate(zip(BASE["alturas_piso_m"], valor.deriva.por_piso), start=1):
        centro = 0.7 * (niveles[i].ux - niveles[i - 1].ux) / 1000 / h
        assert centro < piso.deriva_relativa < 2 * centro
