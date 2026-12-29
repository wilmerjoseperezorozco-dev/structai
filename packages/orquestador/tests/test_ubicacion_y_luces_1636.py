"""Edificio 3D: Aa y Av contra el Apéndice A-4, capacidad según la amenaza y luz libre de la losa (#1635 y #1636)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_edificio_3d as de

BASE = dict(luces_x_m=(5.0,), luces_y_m=(5.0,), alturas_piso_m=(3.0,), columnas_mm=(400.0,), vigas_mm=((300.0, 400.0),),
            carga_muerta_kpa=4.0, carga_viva_kpa=1.8, aa=0.10, av=0.10, perfil_suelo="D", capacidad="DMI", losa="dos_direcciones")


def _p(**k):
    return de.ProyectoEdificio3D(**{**BASE, **k})


@pytest.mark.parametrize("aa, av, permitidas", [(0.10, 0.10, "DMI DMO DES"), (0.15, 0.10, "DMO DES"), (0.10, 0.20, "DMO DES"), (0.25, 0.25, "DES")])
def test_capacidad_permitida_por_la_tabla_a33(aa, av, permitidas):
    for cap in ("DMI", "DMO", "DES"):
        if cap in permitidas.split():
            _p(aa=aa, av=av, capacidad=cap)
        else:
            with pytest.raises(ValueError, match="Tabla A.3-3"):
                _p(aa=aa, av=av, capacidad=cap)


def test_aa_av_contra_el_apendice_a4():
    assert de.avisos_ubicacion(_p()) == []                                   # sin municipio no hay con qué comparar
    assert de.avisos_ubicacion(_p(divipola="08001")) == []                   # Barranquilla: 0,10 y 0,10
    aviso, = de.avisos_ubicacion(_p(divipola="76001"))                       # Cali: 0,25 y 0,25
    assert "0.25" in aviso and "microzonificación" in aviso
    assert aviso in de.disenar_edificio(_p(divipola="76001")).advertencias
    with pytest.raises(ValueError):
        de.disenar_edificio(_p(divipola="99999"))


@pytest.mark.parametrize("luz", [0.30, 0.20])
def test_vano_sin_luz_libre(luz):
    with pytest.raises(ValueError, match="luz libre"):
        _p(luces_x_m=(luz,))


def test_con_valores_nacionales_avisa_la_microzonificacion_76():
    f = de._a4.buscar(codigo="11001")
    aviso, = de.avisos_ubicacion(_p(divipola="11001", aa=f["aa"], av=f["av"], capacidad="DMO"))
    assert "Bogotá" in aviso and "REEMPLAZA" in aviso
